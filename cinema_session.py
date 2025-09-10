from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta


class CinemaSession(models.Model):
    _name = 'cinema.session'
    _description = 'Séance de cinéma'
    _order = 'start_time desc'

    name = fields.Char('Nom de la séance', compute='_compute_name', store=True)
    movie_id = fields.Many2one('cinema.movie', string='Film', required=True)
    room_id = fields.Many2one('cinema.room', string='Salle', required=True)
    start_time = fields.Datetime('Heure de début', required=True)
    end_time = fields.Datetime('Heure de fin', compute='_compute_end_time', store=True)
    
    # Prix
    base_price = fields.Float('Prix de base', related='movie_id.base_price', store=True)
    price_multiplier = fields.Float('Multiplicateur de prix', default=1.0,
                                  help="Multiplicateur pour ajuster le prix selon l'horaire")
    final_price = fields.Float('Prix final', compute='_compute_final_price', store=True)
    
    # Statut
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('confirmed', 'Confirmée'),
        ('in_progress', 'En cours'),
        ('finished', 'Terminée'),
        ('cancelled', 'Annulée'),
    ], string='Statut', default='draft')
    
    # Capacité et réservations
    total_seats = fields.Integer('Places totales', related='room_id.capacity', store=True)
    seats_sold = fields.Integer('Places vendues', compute='_compute_seats_info')
    seats_available = fields.Integer('Places disponibles', compute='_compute_seats_info')
    occupancy_rate = fields.Float('Taux d\'occupation (%)', compute='_compute_seats_info')
    
    # Relations
    reservation_ids = fields.One2many('cinema.reservation', 'session_id', string='Réservations')
    ticket_ids = fields.One2many('cinema.ticket', 'session_id', string='Billets')
    
    # Statistiques
    total_revenue = fields.Float('Chiffre d\'affaires', compute='_compute_revenue')
    
    @api.depends('movie_id', 'room_id', 'start_time')
    def _compute_name(self):
        for session in self:
            if session.movie_id and session.room_id and session.start_time:
                start_str = session.start_time.strftime('%d/%m/%Y %H:%M')
                session.name = f"{session.movie_id.name} - {session.room_id.name} - {start_str}"
            else:
                session.name = "Nouvelle séance"
    
    @api.depends('start_time', 'movie_id.duration')
    def _compute_end_time(self):
        for session in self:
            if session.start_time and session.movie_id.duration:
                session.end_time = session.start_time + timedelta(minutes=session.movie_id.duration + 30)  # +30min pour nettoyage
            else:
                session.end_time = False
    
    @api.depends('base_price', 'price_multiplier')
    def _compute_final_price(self):
        for session in self:
            session.final_price = session.base_price * session.price_multiplier
    
    @api.depends('reservation_ids', 'total_seats')
    def _compute_seats_info(self):
        for session in self:
            confirmed_reservations = session.reservation_ids.filtered(lambda r: r.state in ['confirmed', 'paid'])
            session.seats_sold = sum(confirmed_reservations.mapped('quantity'))
            session.seats_available = session.total_seats - session.seats_sold
            session.occupancy_rate = (session.seats_sold / session.total_seats * 100) if session.total_seats > 0 else 0
    
    @api.depends('reservation_ids')
    def _compute_revenue(self):
        for session in self:
            paid_reservations = session.reservation_ids.filtered(lambda r: r.state == 'paid')
            session.total_revenue = sum(paid_reservations.mapped('total_amount'))
    
    @api.constrains('start_time', 'room_id')
    def _check_room_availability(self):
        for session in self:
            if session.start_time and session.end_time and session.room_id:
                overlapping_sessions = self.search([
                    ('id', '!=', session.id),
                    ('room_id', '=', session.room_id.id),
                    ('state', '!=', 'cancelled'),
                    '|',
                    '&', ('start_time', '<=', session.start_time), ('end_time', '>', session.start_time),
                    '&', ('start_time', '<', session.end_time), ('end_time', '>=', session.end_time),
                ])
                if overlapping_sessions:
                    raise ValidationError(f"La salle {session.room_id.name} est déjà occupée à cette heure.")
    
    @api.constrains('start_time')
    def _check_start_time(self):
        for session in self:
            if session.start_time and session.start_time < fields.Datetime.now():
                raise ValidationError("L'heure de début ne peut pas être dans le passé.")
    
    def action_confirm(self):
        self.state = 'confirmed'
    
    def action_start(self):
        self.state = 'in_progress'
    
    def action_finish(self):
        self.state = 'finished'
    
    def action_cancel(self):
        if self.reservation_ids.filtered(lambda r: r.state == 'paid'):
            raise UserError("Impossible d'annuler une séance avec des réservations payées.")
        self.state = 'cancelled'
        self.reservation_ids.action_cancel()
    
    def get_available_seats(self):
        """Retourne la liste des sièges disponibles pour cette séance"""
        reserved_seats = self.reservation_ids.filtered(
            lambda r: r.state in ['confirmed', 'paid']
        ).mapped('seat_ids')
        
        available_seats = self.room_id.seat_ids.filtered(
            lambda s: s.active and not s.maintenance and s.id not in reserved_seats.ids
        )
        return available_seats
    
    def check_seat_availability(self, seat_ids):
        """Vérifie si les sièges sont disponibles"""
        available_seats = self.get_available_seats()
        requested_seats = self.env['cinema.seat'].browse(seat_ids)
        
        unavailable_seats = requested_seats - available_seats
        if unavailable_seats:
            raise ValidationError(f"Les sièges suivants ne sont pas disponibles: {', '.join(unavailable_seats.mapped('name'))}")
        
        return True
