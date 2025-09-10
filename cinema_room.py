from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CinemaRoom(models.Model):
    _name = 'cinema.room'
    _description = 'Salle de cinéma'
    _order = 'name'

    name = fields.Char('Nom de la salle', required=True)
    capacity = fields.Integer('Capacité totale', required=True)
    rows = fields.Integer('Nombre de rangées', required=True)
    seats_per_row = fields.Integer('Sièges par rangée', required=True)
    
    # Configuration technique
    screen_type = fields.Selection([
        ('standard', 'Standard'),
        ('imax', 'IMAX'),
        ('3d', '3D'),
        ('4dx', '4DX'),
        ('dolby', 'Dolby Atmos'),
    ], string='Type d\'écran', default='standard')
    
    sound_system = fields.Selection([
        ('stereo', 'Stéréo'),
        ('surround', 'Surround 5.1'),
        ('dolby', 'Dolby Atmos'),
        ('thx', 'THX'),
    ], string='Système audio', default='stereo')
    
    # Statut
    active = fields.Boolean('Active', default=True)
    maintenance_mode = fields.Boolean('En maintenance', default=False)
    
    # Relations
    session_ids = fields.One2many('cinema.session', 'room_id', string='Séances')
    seat_ids = fields.One2many('cinema.seat', 'room_id', string='Sièges')
    
    # Statistiques
    session_count = fields.Integer('Nombre de séances', compute='_compute_statistics')
    occupancy_rate = fields.Float('Taux d\'occupation (%)', compute='_compute_statistics')
    
    @api.depends('session_ids', 'capacity')
    def _compute_statistics(self):
        for room in self:
            room.session_count = len(room.session_ids)
            if room.capacity > 0 and room.session_ids:
                total_seats_sold = sum(room.session_ids.mapped('seats_sold'))
                total_available_seats = len(room.session_ids) * room.capacity
                room.occupancy_rate = (total_seats_sold / total_available_seats) * 100 if total_available_seats > 0 else 0
            else:
                room.occupancy_rate = 0
    
    @api.constrains('capacity', 'rows', 'seats_per_row')
    def _check_capacity(self):
        for room in self:
            if room.capacity <= 0:
                raise ValidationError("La capacité doit être positive.")
            if room.rows <= 0 or room.seats_per_row <= 0:
                raise ValidationError("Le nombre de rangées et de sièges par rangée doivent être positifs.")
            if room.rows * room.seats_per_row != room.capacity:
                raise ValidationError("La capacité doit correspondre au nombre de rangées × sièges par rangée.")
    
    @api.model
    def create(self, vals):
        room = super().create(vals)
        room._create_seats()
        return room
    
    def write(self, vals):
        result = super().write(vals)
        if any(field in vals for field in ['rows', 'seats_per_row', 'capacity']):
            for room in self:
                room.seat_ids.unlink()
                room._create_seats()
        return result
    
    def _create_seats(self):
        """Créer automatiquement les sièges de la salle"""
        seats_data = []
        for row in range(1, self.rows + 1):
            for seat_num in range(1, self.seats_per_row + 1):
                seat_name = f"{chr(64 + row)}{seat_num:02d}"  # A01, A02, B01, etc.
                seats_data.append({
                    'name': seat_name,
                    'room_id': self.id,
                    'row_number': row,
                    'seat_number': seat_num,
                })
        self.env['cinema.seat'].create(seats_data)


class CinemaSeat(models.Model):
    _name = 'cinema.seat'
    _description = 'Siège de cinéma'
    _order = 'room_id, row_number, seat_number'

    name = fields.Char('Numéro de siège', required=True)
    room_id = fields.Many2one('cinema.room', string='Salle', required=True, ondelete='cascade')
    row_number = fields.Integer('Numéro de rangée', required=True)
    seat_number = fields.Integer('Numéro de siège', required=True)
    
    # Type de siège
    seat_type = fields.Selection([
        ('standard', 'Standard'),
        ('premium', 'Premium'),
        ('vip', 'VIP'),
        ('disabled', 'PMR'),
    ], string='Type de siège', default='standard')
    
    # Statut
    active = fields.Boolean('Actif', default=True)
    maintenance = fields.Boolean('En maintenance', default=False)
    
    # Prix supplémentaire selon le type
    price_supplement = fields.Float('Supplément de prix', default=0.0)
    
    _sql_constraints = [
        ('unique_seat_per_room', 'unique(room_id, row_number, seat_number)', 
         'Un siège avec ce numéro existe déjà dans cette salle.'),
    ]
