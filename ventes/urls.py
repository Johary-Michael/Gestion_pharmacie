from django.urls import path
from . import views

app_name = 'ventes'

urlpatterns = [
    # Interface de caisse POS
    path('caisse/', views.pos_view, name='pos'),
    path('panier/ajouter/', views.panier_ajouter, name='panier_ajouter'),
    path('panier/modifier/', views.panier_modifier, name='panier_modifier'),
    path('panier/supprimer/<int:medicament_id>/', views.panier_supprimer, name='panier_supprimer'),
    path('panier/vider/', views.panier_vider, name='panier_vider'),
    path('valider/', views.vente_valider, name='vente_valider'),

    # Reçus et historique
    path('recu/<int:pk>/', views.VenteDetailView.as_view(), name='recu'),
    path('historique/', views.VenteListView.as_view(), name='vente_list'),

    # Retours et annulations compensatoires (Module I)
    path('vente/<int:pk>/retour/', views.retour_creer_view, name='retour_creer'),
    path('retours/<int:pk>/', views.RetourDetailView.as_view(), name='retour_detail'),
    path('retours/', views.RetourListView.as_view(), name='retour_list'),
    path('retours/export/', views.retour_export_csv, name='retour_export_csv'),
]

