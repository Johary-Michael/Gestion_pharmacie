from django.contrib import admin
from .models import Fournisseur, Client

@admin.register(Fournisseur)
class FournisseurAdmin(admin.ModelAdmin):
    list_display = ('nom_ou_raison_sociale', 'contact_principal', 'telephone', 'email', 'numero_fiscal', 'est_actif')
    list_filter = ('est_actif', 'date_creation')
    search_fields = ('nom_ou_raison_sociale', 'contact_principal', 'telephone', 'email', 'numero_fiscal')
    list_editable = ('est_actif',)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('nom', 'telephone', 'email', 'est_actif', 'date_creation')
    list_filter = ('est_actif', 'date_creation')
    search_fields = ('nom', 'telephone', 'email')
    list_editable = ('est_actif',)
