from django.urls import path
from . import views

app_name = 'rapports'

urlpatterns = [
    # Tableau de bord principal
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('centre-rapports/', views.rapports_hub_view, name='rapports_hub'),

    # Téléchargements PDF ReportLab
    path('pdf/vente/<int:pk>/', views.recu_pdf_download, name='pdf_recu_vente'),
    path('pdf/commande/<int:pk>/', views.commande_pdf_download, name='pdf_commande'),
    path('pdf/reception/<int:pk>/', views.reception_pdf_download, name='pdf_reception'),
    path('pdf/rapport-stock/', views.rapport_stock_pdf_download, name='pdf_rapport_stock'),
    path('pdf/rapport-peremptions/', views.rapport_peremptions_pdf_download, name='pdf_rapport_peremptions'),
    path('pdf/avoir/<int:pk>/', views.avoir_pdf_download, name='pdf_avoir_retour'),
]
