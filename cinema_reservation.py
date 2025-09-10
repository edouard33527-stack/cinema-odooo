from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta


class CinemaReservation(models.Model):
    _name = 'cinema.reservation'
    _description = 'Réservation de cinéma'
    _order = 'create_date desc'
    _rec_name = 'reference'

    reference = fields.Char('Référence', required=True, copy=False, readonly=True, default='New')
    session_id = fields.Many2one('cinema.session', string='Séance', required=True)
    customer_id = fields.Many2one('res.partner', string='Client', required=True)
    
    # Informations de contact
    customer_name = fields.Char('Nom du client', related='customer_id.name', store=True)
    customer_email = fields.Char('Email', related='customer_id.email', store=True)
    customer_phone = fields.Char('Téléphone', related='customer_id.phone', store=True)
    
    # Détails de la réservation
    reservation_date = fields.Datetime('Date de réservation', default=fields.Datetime.now)
    quantity = fields.Integer('Nombre de places', required=True, default=1)
    seat_ids = fields.Many2many('cinema.seat', string='Sièges sélectionnés')
    
    # Prix
    unit_price = fields.Float('Prix unitaire', related='session_id.final_price', store=True)
    total_amount = fields.Float('Montant total', compute='_compute_total_amount', store=True)
    
    # Statut
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('confirmed', 'Confirmée'),
        ('paid', 'Payée'),
        ('cancelled', 'Annulée'),
        ('expired', 'Expirée'),
    ], string='Statut', default='draft')
    
    # Paiement
    payment_method = fields.Selection([
        ('cash', 'Espèces'),
        ('card', 'Carte bancaire'),
        ('online', 'Paiement en ligne'),
        ('voucher', 'Bon d\'achat'),
    ], string='Méthode de paiement')
    
    payment_date = fields.Datetime('Date de paiement')
    payment_reference = fields.Char('Référence de paiement')
    
    # Expiration
    expiry_date = fields.Datetime('Date d\'expiration', compute='_compute_expiry_date', store=True)
    
    # Relations
    ticket_ids = fields.One2many('cinema.ticket', 'reservation_id', string='Billets')
    
    # Informations supplémentaires
    notes = fields.Text('Notes')
    source = fields.Selection([
        ('website', 'Site web'),
        ('counter', 'Guichet'),
        ('phone', 'Téléphone'),
        ('mobile_app', 'Application mobile'),
    ], string='Source de réservation', default='website')
    
    @api.model
    def create(self, vals):
        if vals.get('reference', 'New') == 'New':
            vals['reference'] = self.env['ir.sequence'].next_by_code('cinema.reservation') or 'New'
        return super().create(vals)
    
    @api.depends('quantity', 'unit_price', 'seat_ids')
    def _compute_total_amount(self):
        for reservation in self:
            base_amount = reservation.quantity * reservation.unit_price
            # Ajouter les suppléments pour les sièges premium/VIP
            seat_supplements = sum(reservation.seat_ids.mapped('price_supplement'))
            reservation.total_amount = base_amount + seat_supplements
    
    @api.depends('reservation_date')
    def _compute_expiry_date(self):
        for reservation in self:
            if reservation.reservation_date:
                # Expiration après 30 minutes pour les réservations non confirmées
                reservation.expiry_date = reservation.reservation_date + timedelta(minutes=30)
            else:
                reservation.expiry_date = False
    
    @api.constrains('quantity', 'seat_ids')
    def _check_quantity_seats(self):
        for reservation in self:
            if reservation.seat_ids and len(reservation.seat_ids) != reservation.quantity:
                raise ValidationError("Le nombre de sièges sélectionnés doit correspondre à la quantité.")
    
    @api.constrains('seat_ids', 'session_id')
    def _check_seat_availability(self):
        for reservation in self:
            if reservation.seat_ids and reservation.session_id:
                reservation.session_id.check_seat_availability(reservation.seat_ids.ids)
    
    @api.constrains('session_id')
    def _check_session_availability(self):
        for reservation in self:
            if reservation.session_id.state == 'cancelled':
                raise ValidationError("Impossible de réserver pour une séance annulée.")
            if reservation.session_id.start_time < fields.Datetime.now():
                raise ValidationError("Impossible de réserver pour une séance passée.")
    
    def action_confirm(self):
        """Confirmer la réservation"""
        for reservation in self:
            if reservation.session_id.seats_available < reservation.quantity:
                raise UserError("Pas assez de places disponibles pour cette séance.")
            reservation.state = 'confirmed'
            reservation._generate_tickets()
    
    def action_pay(self):
        """Marquer comme payée"""
        self.ensure_one()
        self.state = 'paid'
        self.payment_date = fields.Datetime.now()
        # Générer les billets si pas encore fait
        if not self.ticket_ids:
            self._generate_tickets()
    
    def action_cancel(self):
        """Annuler la réservation"""
        for reservation in self:
            if reservation.state == 'paid':
                raise UserError("Impossible d'annuler une réservation payée. Contactez l'administration.")
            reservation.state = 'cancelled'
            reservation.ticket_ids.unlink()
    
    def action_expire(self):
        """Marquer comme expirée"""
        self.state = 'expired'
    
    def _generate_tickets(self):
        """Générer les billets pour la réservation"""
        self.ensure_one()
        if self.ticket_ids:
            return  # Billets déjà générés
        
        ticket_vals = []
        for i, seat in enumerate(self.seat_ids):
            ticket_vals.append({
                'reservation_id': self.id,
                'session_id': self.session_id.id,
                'seat_id': seat.id,
                'customer_id': self.customer_id.id,
                'price': self.unit_price + seat.price_supplement,
            })
        
        # Si pas de sièges spécifiques, créer des billets génériques
        if not self.seat_ids:
            for i in range(self.quantity):
                ticket_vals.append({
                    'reservation_id': self.id,
                    'session_id': self.session_id.id,
                    'customer_id': self.customer_id.id,
                    'price': self.unit_price,
                })
        
        self.env['cinema.ticket'].create(ticket_vals)
    
    @api.model
    def _cron_expire_reservations(self):
        """Cron job pour expirer les réservations non confirmées"""
        expired_reservations = self.search([
            ('state', '=', 'draft'),
            ('expiry_date', '<', fields.Datetime.now())
        ])
        expired_reservations.action_expire()
    
    def send_confirmation_email(self):
        """Envoyer un email de confirmation"""
        template = self.env.ref('cinema_management.email_template_reservation_confirmation', False)
        if template:
            template.send_mail(self.id, force_send=True)
    
    def get_qr_code_data(self):
        """Données pour le QR code du billet"""
        return f"CINEMA-{self.reference}-{self.session_id.id}"
