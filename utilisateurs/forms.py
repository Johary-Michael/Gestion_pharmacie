from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils.translation import gettext_lazy as _
from .models import Utilisateur

class ConnexionForm(AuthenticationForm):
    """Formulaire de connexion personnalisé avec classes Bootstrap 5."""
    username = forms.CharField(
        label=_("Identifiant ou nom d'utilisateur"),
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': "Ex: admin, pharmacien, caissier...",
            'autofocus': True,
            'autocomplete': 'username',
        })
    )
    password = forms.CharField(
        label=_("Mot de passe"),
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': "Votre mot de passe",
            'autocomplete': 'current-password',
        })
    )


class InscriptionForm(UserCreationForm):
    """Formulaire d'inscription avec sélection de profil et styles Bootstrap 5."""
    first_name = forms.CharField(
        label=_("Prénom"),
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': "Ex: Jean, Aina, Paul..."
        })
    )
    last_name = forms.CharField(
        label=_("Nom de famille"),
        max_length=50,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': "Ex: Rakoto, Rasoa..."
        })
    )
    email = forms.EmailField(
        label=_("Adresse e-mail professionnelle"),
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': "nom@pharmagest.local"
        })
    )
    telephone = forms.CharField(
        label=_("Numéro de téléphone"),
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': "034 00 000 00"
        })
    )
    role = forms.ChoiceField(
        label=_("Rôle métier attribué"),
        choices=[
            (Utilisateur.Role.CAISSIER, _('Caissier (Point de vente POS, encaissement, retours)')),
            (Utilisateur.Role.GESTIONNAIRE_STOCK, _('Gestionnaire de Stock (Achats, réceptions, lots)')),
            (Utilisateur.Role.RESPONSABLE_GESTION, _('Responsable de Gestion (Statistiques, KPIs, rapports)')),
            (Utilisateur.Role.PHARMACIEN, _('Pharmacien Responsable (Supervision métier complète)')),
        ],
        initial=Utilisateur.Role.CAISSIER,
        widget=forms.Select(attrs={
            'class': 'form-select',
        }),
        help_text=_("Définit vos accès aux fonctionnalités conformément à la règle RG11.")
    )

    class Meta(UserCreationForm.Meta):
        model = Utilisateur
        fields = ('username', 'first_name', 'last_name', 'email', 'telephone', 'role')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': "Choisissez un identifiant unique (ex: jrakoto)"
        })
        self.fields['username'].label = _("Identifiant (login)")
        self.fields['username'].help_text = _("Caractères alphanumériques uniquement.")
        
        # Styliser les champs de mot de passe générés par UserCreationForm
        if 'password' in self.fields:
            self.fields['password'].widget.attrs.update({'class': 'form-control'})
        if 'password2' in self.fields:
            self.fields['password2'].widget.attrs.update({'class': 'form-control'})

