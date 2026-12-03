from django.contrib import admin
from django.utils.html import format_html
from .models import LotStock, MouvementStock

@admin.register(LotStock)
class LotStockAdmin(admin.ModelAdmin):
    list_display = (
        'numero_lot',
        'medicament',
        'quantite_restante',
        'quantite_initiale',
        'date_peremption',
        'etat_peremption_display',
        'prix_achat_unitaire',
        'statut'
    )
    list_filter = ('statut', 'date_peremption', 'medicament__categorie')
    search_fields = ('numero_lot', 'medicament__nom_commercial', 'medicament__code_barres')
    list_editable = ('statut',)
    readonly_fields = ('date_reception',)

    def etat_peremption_display(self, obj):
        if obj.est_perime:
            return format_html('<span style="background-color: #f8d7da; color: #721c24; padding: 2px 8px; border-radius: 4px; font-weight: bold;">PÉRIMÉ</span>')
        elif obj.est_proche_peremption:
            jours = obj.jours_avant_peremption
            return format_html('<span style="background-color: #fff3cd; color: #856404; padding: 2px 8px; border-radius: 4px;">Expire dans {}j</span>', jours)
        return format_html('<span style="background-color: #d1e7dd; color: #0f5132; padding: 2px 8px; border-radius: 4px;">Valide</span>')
    etat_peremption_display.short_description = "État péremption"


@admin.register(MouvementStock)
class MouvementStockAdmin(admin.ModelAdmin):
    list_display = (
        'date_mouvement',
        'lot_medicament_display',
        'type_mouvement',
        'quantite_display',
        'quantite_avant',
        'quantite_apres',
        'reference_document',
        'auteur'
    )
    list_filter = ('type_mouvement', 'date_mouvement', 'auteur')
    search_fields = ('lot__numero_lot', 'lot__medicament__nom_commercial', 'reference_document', 'motif')
    readonly_fields = (
        'date_mouvement', 'lot', 'type_mouvement', 'quantite',
        'quantite_avant', 'quantite_apres', 'reference_document', 'motif', 'auteur'
    )

    def lot_medicament_display(self, obj):
        return f"{obj.lot.medicament.nom_commercial} (Lot: {obj.lot.numero_lot})"
    lot_medicament_display.short_description = "Médicament / Lot"

    def quantite_display(self, obj):
        color = "#198754" if obj.quantite > 0 else "#dc3545"
        signe = "+" if obj.quantite > 0 else ""
        return format_html('<strong style="color: {};">{}{}</strong>', color, signe, obj.quantite)
    quantite_display.short_description = "Quantité"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
