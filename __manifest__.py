{
    'name': 'Cinema Management',
    'version': '16.0.1.0.0',
    'category': 'Entertainment',
    'summary': 'Gestion complète d\'un cinéma avec site web',
    'description': """
        Module de gestion de cinéma avec fonctionnalités complètes:
        - Gestion des films et programmation
        - Gestion des salles et séances
        - Système de réservation en ligne
        - Site web public pour les clients
        - Vente de billets et gestion des places
        - Rapports et statistiques
    """,
    'author': 'Votre Nom',
    'website': 'https://www.votre-site.com',
    'depends': [
        'base',
        'website',
        'website_sale',
        'sale',
        'account',
        'portal',
    ],
    'data': [
        'security/cinema_security.xml',
        'security/ir.model.access.csv',
        'data/cinema_data.xml',
        'views/cinema_movie_views.xml',
        'views/cinema_room_views.xml',
        'views/cinema_session_views.xml',
        'views/cinema_reservation_views.xml',
        'views/cinema_menus.xml',
        'views/website_cinema_templates.xml',
        'reports/cinema_reports.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'cinema_management/static/src/css/cinema_frontend.css',
            'cinema_management/static/src/js/cinema_frontend.js',
        ],
        'web.assets_backend': [
            'cinema_management/static/src/css/cinema_backend.css',
        ],
    },
    'demo': [
        'demo/cinema_demo.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
