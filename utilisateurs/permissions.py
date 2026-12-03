from functools import wraps
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.conf import settings
from .models import Utilisateur

# Rôles simplifiés pour lisibilité
ROLE_ADMIN = Utilisateur.Role.ADMIN
ROLE_PHARMACIEN = Utilisateur.Role.PHARMACIEN
ROLE_STOCK = Utilisateur.Role.GESTIONNAIRE_STOCK
ROLE_CAISSIER = Utilisateur.Role.CAISSIER
ROLE_GESTION = Utilisateur.Role.RESPONSABLE_GESTION

# Groupes de permissions métier
ROLES_TOUS = [ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_STOCK, ROLE_CAISSIER, ROLE_GESTION]

# Gestion du catalogue : modification réservée au Pharmacien & Admin (RG11)
ROLES_CATALOGUE_ECRITURE = [ROLE_ADMIN, ROLE_PHARMACIEN]
ROLES_CATALOGUE_LECTURE = ROLES_TOUS

# Achats et Réceptions de stock : Pharmacien, Stockiste, Admin
ROLES_ACHAT_ECRITURE = [ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_STOCK]
ROLES_ACHAT_LECTURE = [ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_STOCK, ROLE_GESTION]

# Ventes et Caisse POS : Caissier, Pharmacien, Admin
ROLES_VENTE = [ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_CAISSIER]
ROLES_VENTE_LECTURE = [ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_CAISSIER, ROLE_GESTION]

# Rapports Financiers & Tableau de bord : Admin, Pharmacien, Responsable de gestion
ROLES_RAPPORTS = [ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_GESTION]


def user_has_role(user, allowed_roles):
    """Vérifie si l'utilisateur possède l'un des rôles autorisés."""
    if not user.is_authenticated:
        return False
    if user.is_superuser or getattr(user, 'role', None) == ROLE_ADMIN:
        return True
    return getattr(user, 'role', None) in allowed_roles


def render_403_access_denied(request, allowed_roles=None):
    """Rend une page 403 explicative des règles de sécurité (RG11)."""
    context = {
        'user_role': request.user.get_role_display() if request.user.is_authenticated else "Non connecté",
        'allowed_roles': allowed_roles or [],
    }
    return render(request, '403.html', context, status=403)


def role_required(*allowed_roles):
    """
    Décorateur pour les vues fonctions (FBV).
    RG11 : Les utilisateurs ne peuvent accéder qu'aux fonctions autorisées.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
            if not user_has_role(request.user, allowed_roles):
                return render_403_access_denied(request, allowed_roles)
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


class RoleRequiredMixin:
    """
    Mixin pour les vues basées sur les classes (CBV).
    Vérifie l'authentification et le rôle de l'utilisateur.
    """
    allowed_roles = []

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
        if not user_has_role(request.user, self.allowed_roles):
            return render_403_access_denied(request, self.allowed_roles)
        return super().dispatch(request, *args, **kwargs)
