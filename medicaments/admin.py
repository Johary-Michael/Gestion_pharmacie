from django.contrib import admin
from django.utils.html import format_html
from .models import Categorie, Medicament

@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ('nom', 'total_medicaments', 'date_creation')
    search_fields = ('nom', 'description')

    def total_medicaments(self, obj):
        return obj.medicaments.count()
    total_medicaments.short_description = "Nombre de médicaments"


@admin.register(Medicament)
class MedicamentAdmin(admin.ModelAdmin):
    list_display = (
        'apercu_photo',
        'nom_commercial',
        'denomination_commune',
        'categorie',
        'forme',
        'dosage',
        'prix_vente_standard',
        'stock_disponible_display',
        'statut'
    )
    list_filter = ('statut', 'forme', 'categorie', 'laboratoire')
    search_fields = ('nom_commercial', 'denomination_commune', 'code_barres', 'laboratoire')
    readonly_fields = ('apercu_photo_large', 'date_creation', 'date_modification')
    list_editable = ('statut',)

    def apercu_photo(self, obj):
        if obj.photo:
            return format_html('<img src="{}" style="width: 40px; height: 40px; object-fit: cover; border-radius: 4px;" />', obj.photo.url)
        return "—"
    apercu_photo.short_description = "Photo"

    def apercu_photo_large(self, obj):
        if obj.photo:
            return format_html('<img src="{}" style="max-width: 200px; max-height: 200px; border-radius: 6px;" />', obj.photo.url)
        return "Aucune photo enregistrée"
    apercu_photo_large.short_description = "Aperçu de la photo"

    def stock_disponible_display(self, obj):
        stock = obj.stock_total_disponible
        if stock <= 0:
            return format_html('<span style="color: #dc3545; font-weight: bold;">Rupture (0)</span>')
        elif stock <= obj.seuil_alerte:
            return format_html('<span style="color: #fd7e14; font-weight: bold;">Faible ({})</span>', stock)
        return format_html('<span style="color: #198754;">{}</span>', stock)
    stock_disponible_display.short_description = "Stock disponible"
