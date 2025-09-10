from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CinemaMovie(models.Model):
    _name = 'cinema.movie'
    _description = 'Film de cinéma'
    _order = 'name'

    name = fields.Char('Titre du film', required=True)
    description = fields.Text('Synopsis')
    director = fields.Char('Réalisateur')
    actors = fields.Text('Acteurs principaux')
    genre_ids = fields.Many2many('cinema.genre', string='Genres')
    duration = fields.Integer('Durée (minutes)', required=True)
    release_date = fields.Date('Date de sortie')
    poster = fields.Image('Affiche', max_width=1920, max_height=1920)
    trailer_url = fields.Char('URL de la bande-annonce')
    
    # Classification
    age_rating = fields.Selection([
        ('all', 'Tous publics'),
        ('12', 'Interdit aux moins de 12 ans'),
        ('16', 'Interdit aux moins de 16 ans'),
        ('18', 'Interdit aux moins de 18 ans'),
    ], string='Classification', default='all')
    
    # Statut
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('coming_soon', 'Prochainement'),
        ('now_showing', 'À l\'affiche'),
        ('archived', 'Archivé'),
    ], string='Statut', default='draft')
    
    # Prix
    base_price = fields.Float('Prix de base', digits='Product Price')
    
    # Relations
    session_ids = fields.One2many('cinema.session', 'movie_id', string='Séances')
    session_count = fields.Integer('Nombre de séances', compute='_compute_session_count')
    
    # Statistiques
    total_reservations = fields.Integer('Total réservations', compute='_compute_statistics')
    total_revenue = fields.Float('Chiffre d\'affaires', compute='_compute_statistics')
    
    @api.depends('session_ids')
    def _compute_session_count(self):
        for movie in self:
            movie.session_count = len(movie.session_ids)
    
    @api.depends('session_ids.reservation_ids')
    def _compute_statistics(self):
        for movie in self:
            reservations = movie.session_ids.mapped('reservation_ids')
            movie.total_reservations = len(reservations)
            movie.total_revenue = sum(reservations.mapped('total_amount'))
    
    @api.constrains('duration')
    def _check_duration(self):
        for movie in self:
            if movie.duration <= 0:
                raise ValidationError("La durée du film doit être positive.")
    
    def action_set_now_showing(self):
        self.state = 'now_showing'
    
    def action_archive(self):
        self.state = 'archived'


class CinemaGenre(models.Model):
    _name = 'cinema.genre'
    _description = 'Genre de film'
    _order = 'name'

    name = fields.Char('Genre', required=True)
    description = fields.Text('Description')
    movie_ids = fields.Many2many('cinema.movie', string='Films')
    movie_count = fields.Integer('Nombre de films', compute='_compute_movie_count')
    
    @api.depends('movie_ids')
    def _compute_movie_count(self):
        for genre in self:
            genre.movie_count = len(genre.movie_ids)
