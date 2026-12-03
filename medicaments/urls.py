from django.urls import path
from . import views

app_name = 'medicaments'

urlpatterns = [
    # Médicaments
    path('', views.MedicamentListView.as_view(), name='medicament_list'),
    path('nouveau/', views.MedicamentCreateView.as_view(), name='medicament_create'),
    path('<int:pk>/', views.MedicamentDetailView.as_view(), name='medicament_detail'),
    path('<int:pk>/modifier/', views.MedicamentUpdateView.as_view(), name='medicament_update'),
    path('<int:pk>/supprimer/', views.MedicamentDeleteOrArchiveView.as_view(), name='medicament_delete'),

    # Catégories
    path('categories/', views.CategorieListView.as_view(), name='categorie_list'),
    path('categories/nouvelle/', views.CategorieCreateView.as_view(), name='categorie_create'),
    path('categories/<int:pk>/modifier/', views.CategorieUpdateView.as_view(), name='categorie_update'),
    path('categories/<int:pk>/supprimer/', views.CategorieDeleteView.as_view(), name='categorie_delete'),
]
