from django.contrib import admin
from .models import Vente, LigneVente, RetourVente, LigneRetourVente

class LigneVenteInline(admin.TabularInline):
    model = LigneVente
    extra = 0
    readonly_fields = ('medicament', 'lot', 'quantite', 'prix_unitaire', 'sous_total')

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Vente)
class VenteAdmin(admin.ModelAdmin):
    list_display = ('numero_vente', 'nom_client_comptoir', 'date_vente', 'mode_paiement', 'montant_total', 'caissier', 'statut')
    list_filter = ('statut', 'mode_paiement', 'date_vente', 'caissier')
    search_fields = ('numero_vente', 'nom_client_comptoir', 'reference_paiement')
    inlines = [LigneVenteInline]
    readonly_fields = ('numero_vente', 'date_vente', 'montant_total', 'montant_recu', 'monnaie_rendue', 'caissier', 'date_enregistrement')

    def has_delete_permission(self, request, obj=None):
        # RG10 : Les ventes ne sont pas supprimées sans traçabilité
        return False


class LigneRetourVenteInline(admin.TabularInline):
    model = LigneRetourVente
    extra = 0
    readonly_fields = ('medicament', 'lot', 'quantite_retournee', 'prix_unitaire', 'sous_total', 'remis_en_stock')

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RetourVente)
class RetourVenteAdmin(admin.ModelAdmin):
    list_display = ('numero_retour', 'vente', 'operateur', 'type_retour', 'montant_total_rembourse', 'mode_remboursement', 'remis_en_stock', 'date_retour')
    list_filter = ('type_retour', 'mode_remboursement', 'remis_en_stock', 'date_retour', 'operateur')
    search_fields = ('numero_retour', 'vente__numero_vente', 'motif')
    inlines = [LigneRetourVenteInline]
    readonly_fields = ('numero_retour', 'vente', 'operateur', 'type_retour', 'montant_total_rembourse', 'mode_remboursement', 'remis_en_stock', 'date_retour', 'motif')

    def has_delete_permission(self, request, obj=None):
        # RG11 : Aucune suppression sans traçabilité
        return False

