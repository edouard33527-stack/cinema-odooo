from odoo import models, fields, api
import qrcode
import base64
from io import BytesIO


class CinemaTicket(models.Model):
    _name = 'cinema.ticket'
    _description = 'Billet de cinéma'
    _order = 'create_date desc'
    _rec_name = 'ticket_number'

    ticket_number = fields.Char('Numéro de billet', required=True, copy=False, readonly=True, default='New')
    reservation_id = fields.Many2one('cinema.reservation', string='Réservation', required=True, ondelete='cascade')
    session_id = fields.Many2one('cinema.session', string='Séance', required=True)
    seat_id = fields.Many2one('cinema.seat', string='Siège')
    customer_id = fields.Many2one('res.partner', string='Client', required=True)
    
    # Informations du film et de la séance
    movie_name = fields.Char('Film', related='session_id.movie_id.name', store=True)
    room_name = fields.Char('Salle', related='session_id.room_id.name', store=True)
    session_time = fields.Datetime('Heure de séance', related='session_id.start_time', store=True)
    seat_name = fields.Char('Siège', related='seat_id.name', store=True)
    
    # Prix et paiement
    price = fields.Float('Prix', required=True)
    
    # Statut du billet
    state = fields.Selection([
        ('valid', 'Valide'),
        ('used', 'Utilisé'),
        ('cancelled', 'Annulé'),
        ('expired', 'Expiré'),
    ], string='Statut', default='valid')
    
    # Contrôle d'accès
    scanned_date = fields.Datetime('Date de scan')
    scanned_by = fields.Many2one('res.users', string='Scanné par')
    
    # QR Code
    qr_code = fields.Binary('QR Code', compute='_compute_qr_code')
    qr_code_data = fields.Char('Données QR Code', compute='_compute_qr_code_data')
    
    @api.model
    def create(self, vals):
        if vals.get('ticket_number', 'New') == 'New':
            vals['ticket_number'] = self.env['ir.sequence'].next_by_code('cinema.ticket') or 'New'
        return super().create(vals)
    
    @api.depends('ticket_number', 'session_id', 'seat_id')
    def _compute_qr_code_data(self):
        for ticket in self:
            data_parts = [
                f"TICKET:{ticket.ticket_number}",
                f"SESSION:{ticket.session_id.id}",
                f"MOVIE:{ticket.movie_name}",
                f"ROOM:{ticket.room_name}",
                f"SEAT:{ticket.seat_name or 'N/A'}",
                f"TIME:{ticket.session_time.strftime('%Y%m%d%H%M') if ticket.session_time else ''}",
            ]
            ticket.qr_code_data = "|".join(data_parts)
    
    @api.depends('qr_code_data')
    def _compute_qr_code(self):
        for ticket in self:
            if ticket.qr_code_data:
                qr = qrcode.QRCode(version=1, box_size=10, border=5)
                qr.add_data(ticket.qr_code_data)
                qr.make(fit=True)
                
                img = qr.make_image(fill_color="black", back_color="white")
                buffer = BytesIO()
                img.save(buffer, format='PNG')
                ticket.qr_code = base64.b64encode(buffer.getvalue())
            else:
                ticket.qr_code = False
    
    def action_scan(self):
        """Scanner le billet à l'entrée"""
        self.ensure_one()
        if self.state != 'valid':
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Billet invalide',
                    'message': f'Ce billet est {self.state}',
                    'type': 'warning'
                }
            }
        
        # Vérifier si la séance a commencé
        if self.session_time > fields.Datetime.now():
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Trop tôt',
                    'message': 'La séance n\'a pas encore commencé',
                    'type': 'warning'
                }
            }
        
        self.state = 'used'
        self.scanned_date = fields.Datetime.now()
        self.scanned_by = self.env.user
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Billet scanné',
                'message': f'Billet {self.ticket_number} validé avec succès',
                'type': 'success'
            }
        }
    
    def action_cancel(self):
        """Annuler le billet"""
        self.state = 'cancelled'
    
    def action_print(self):
        """Imprimer le billet"""
        return self.env.ref('cinema_management.action_report_cinema_ticket').report_action(self)
    
    @api.model
    def scan_qr_code(self, qr_data):
        """Scanner un QR code et valider le billet"""
        try:
            data_parts = qr_data.split('|')
            ticket_info = {}
            for part in data_parts:
                key, value = part.split(':', 1)
                ticket_info[key] = value
            
            ticket_number = ticket_info.get('TICKET')
            if not ticket_number:
                return {'success': False, 'message': 'QR Code invalide'}
            
            ticket = self.search([('ticket_number', '=', ticket_number)], limit=1)
            if not ticket:
                return {'success': False, 'message': 'Billet non trouvé'}
            
            result = ticket.action_scan()
            return {'success': True, 'ticket': ticket.id, 'message': 'Billet validé'}
            
        except Exception as e:
            return {'success': False, 'message': f'Erreur lors du scan: {str(e)}'}


class CinemaTicketType(models.Model):
    _name = 'cinema.ticket.type'
    _description = 'Type de billet'
    
    name = fields.Char('Nom du type', required=True)
    description = fields.Text('Description')
    price_modifier = fields.Float('Modificateur de prix', default=1.0,
                                help="Multiplicateur appliqué au prix de base")
    color = fields.Integer('Couleur')
    
    # Conditions d'application
    age_min = fields.Integer('Âge minimum')
    age_max = fields.Integer('Âge maximum')
    student_only = fields.Boolean('Étudiants uniquement')
    senior_only = fields.Boolean('Seniors uniquement')
    
    active = fields.Boolean('Actif', default=True)
