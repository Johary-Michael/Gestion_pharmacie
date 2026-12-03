from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme
from django.conf import settings

from .forms import ConnexionForm, InscriptionForm
from .models import JournalAudit, Utilisateur

def login_view(request):
    """Vue de connexion sécurisée (Module A)."""
    # Si l'utilisateur est déjà connecté, redirection vers son espace de travail
    if request.user.is_authenticated:
        if request.user.role == Utilisateur.Role.CAISSIER and not request.user.is_superuser:
            return redirect('ventes:pos')
        if request.user.role == Utilisateur.Role.GESTIONNAIRE_STOCK and not request.user.is_superuser:
            return redirect('achats:commande_list')
        return redirect('home')

    next_url = request.GET.get('next') or request.POST.get('next') or 'home'

    if request.method == 'POST':
        form = ConnexionForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if not user.is_active or not getattr(user, 'est_actif_metier', True):
                messages.error(request, "Ce compte utilisateur a été désactivé par l'administrateur.")
                return render(request, 'utilisateurs/login.html', {'form': form, 'next': next_url})

            login(request, user)
            messages.success(request, f"Bienvenue {user.get_full_name() or user.username} ! Vous êtes connecté en tant que {user.get_role_display()}.")

            # Traçabilité d'audit
            client_ip = request.META.get('REMOTE_ADDR')
            JournalAudit.objects.create(
                utilisateur=user,
                action=JournalAudit.Action.MODIFICATION,
                entite="SessionUtilisateur",
                entite_id=str(user.pk),
                description=f"Connexion réussie de l'utilisateur {user.username} ({user.get_role_display()})",
                adresse_ip=client_ip
            )

            # Redirection selon next_url ou selon le rôle si accueil par défaut
            if next_url not in ['home', '/', '']:
                if url_has_allowed_host_and_scheme(url=next_url, allowed_hosts={request.get_host()}):
                    return redirect(next_url)

            # Redirection intelligente par rôle métier
            if user.role == Utilisateur.Role.CAISSIER and not user.is_superuser:
                return redirect('ventes:pos')
            if user.role == Utilisateur.Role.GESTIONNAIRE_STOCK and not user.is_superuser:
                return redirect('achats:commande_list')
            return redirect('home')
        else:
            messages.error(request, "Identifiant ou mot de passe incorrect. Veuillez vérifier vos accès.")
    else:
        form = ConnexionForm()

    return render(request, 'utilisateurs/login.html', {
        'form': form,
        'next': next_url
    })


def register_view(request):
    """Création de compte / Inscription d'un nouvel opérateur."""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_staff = True
            user.save()

            # Enregistrement dans le Journal d'Audit (RG09)
            client_ip = request.META.get('REMOTE_ADDR')
            JournalAudit.objects.create(
                utilisateur=user,
                action=JournalAudit.Action.CREATION,
                entite="Utilisateur",
                entite_id=str(user.pk),
                description=f"Création d'un nouveau compte pour {user.username} ({user.get_role_display()})",
                adresse_ip=client_ip
            )

            # Connexion automatique
            login(request, user)
            messages.success(
                request,
                f"Félicitations {user.get_full_name()} ! Votre compte a été créé avec le rôle {user.get_role_display()}."
            )

            # Redirection vers l'espace de travail correspondant
            if user.role == Utilisateur.Role.CAISSIER:
                return redirect('ventes:pos')
            if user.role == Utilisateur.Role.GESTIONNAIRE_STOCK:
                return redirect('achats:commande_list')
            return redirect('home')
        else:
            messages.error(request, "Veuillez corriger les erreurs indiquées dans le formulaire.")
    else:
        form = InscriptionForm()

    return render(request, 'utilisateurs/register.html', {
        'form': form
    })


def logout_view(request):
    """Vue de déconnexion."""
    if request.user.is_authenticated:
        nom = request.user.get_full_name() or request.user.username
        logout(request)
        messages.info(request, f"Vous avez été déconnecté avec succès. À bientôt, {nom}.")
    return redirect('login')


@login_required
def profil_view(request):
    """Affichage des détails du profil de l'utilisateur connecté."""
    return render(request, 'utilisateurs/profil.html', {
        'user': request.user
    })
