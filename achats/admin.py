from django.contrib import admin
from .models import CommandeAchat, LigneCommandeAchat, ReceptionAchat, LigneReceptionAchat

class LigneCommandeAchatInline(admin.TabularInline):
    model = LigneCommandeAchat
    extra = 1
    autocomplete_fields = ['medicament']


@admin.register(CommandeAchat)
class CommandeAchatAdmin(admin.ModelAdmin):
    list_display = ('numero_commande', 'fournisseur', 'date_commande', 'statut', 'total_lignes', 'montant_total_display', 'cree_par')
    list_filter = ('statut', 'date_commande', 'fournisseur')
    search_fields = ('numero_commande', 'fournisseur__nom_ou_raison_sociale')
    inlines = [LigneCommandeAchatInline]
    readonly_fields = ('numero_commande', 'date_creation', 'date_modification')

    def total_lignes(self, obj):
        return obj.lignes.count()
    total_lignes.short_description = "Lignes"

    def montant_total_display(self, obj):
        return f"{obj.montant_total} Ar"
    montant_total_display.short_description = "Total"


class LigneReceptionAchatInline(admin.TabularInline):
    model = LigneReceptionAchat
    extra = 0
    readonly_fields = ('medicament', 'numero_lot', 'date_peremption', 'quantite_recue', 'prix_achat_unitaire', 'lot_stock')


@admin.register(ReceptionAchat)
class ReceptionAchatAdmin(admin.ModelAdmin):
    list_display = ('numero_reception', 'fournisseur', 'commande', 'numero_bl_fournisseur', 'date_reception', 'receptionnaire')
    list_filter = ('date_reception', 'fournisseur')
    search_fields = ('numero_reception', 'numero_bl_fournisseur', 'fournisseur__nom_ou_raison_sociale')
    inlines = [LigneReceptionAchatInline]
    readonly_fields = ('numero_reception', 'date_enregistrement')
