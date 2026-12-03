from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Utilisateur, JournalAudit

@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Informations métier PharmaGest', {
            'fields': ('role', 'telephone', 'est_actif_metier')
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Informations métier PharmaGest', {
            'fields': ('role', 'telephone', 'est_actif_metier')
        }),
    )
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_staff', 'est_actif_metier')
    list_filter = ('role', 'is_staff', 'is_superuser', 'est_actif_metier')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'telephone')


@admin.register(JournalAudit)
class JournalAuditAdmin(admin.ModelAdmin):
    list_display = ('date_action', 'utilisateur', 'action', 'entite', 'entite_id', 'adresse_ip')
    list_filter = ('action', 'entite', 'date_action')
    search_fields = ('entite', 'entite_id', 'description', 'utilisateur__username')
    readonly_fields = ('date_action', 'utilisateur', 'action', 'entite', 'entite_id', 'description', 'adresse_ip')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
