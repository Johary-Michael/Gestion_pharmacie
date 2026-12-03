from django.urls import path
from . import views

app_name = 'partenaires'

urlpatterns = [
    path('fournisseurs/', views.FournisseurListView.as_view(), name='fournisseur_list'),
    path('fournisseurs/nouveau/', views.FournisseurCreateView.as_view(), name='fournisseur_create'),
    path('fournisseurs/<int:pk>/', views.FournisseurDetailView.as_view(), name='fournisseur_detail'),
    path('fournisseurs/<int:pk>/modifier/', views.FournisseurUpdateView.as_view(), name='fournisseur_update'),
    path('fournisseurs/<int:pk>/toggle-statut/', views.fournisseur_toggle_statut, name='fournisseur_toggle_statut'),
]
