from django.urls import path
from . import views

app_name = 'achats'

urlpatterns = [
    # Commandes
    path('commandes/', views.CommandeAchatListView.as_view(), name='commande_list'),
    path('commandes/nouvelle/', views.commande_achat_create, name='commande_create'),
    path('commandes/<int:pk>/', views.CommandeAchatDetailView.as_view(), name='commande_detail'),
    path('commandes/<int:pk>/valider/', views.commande_valider, name='commande_valider'),
    path('commandes/<int:pk>/annuler/', views.commande_annuler, name='commande_annuler'),

    # Réceptions de stock
    path('commandes/<int:commande_pk>/receptionner/', views.reception_creer_pour_commande, name='reception_creer'),
    path('receptions/', views.ReceptionAchatListView.as_view(), name='reception_list'),
    path('receptions/<int:pk>/', views.ReceptionAchatDetailView.as_view(), name='reception_detail'),
]
