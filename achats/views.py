from decimal import Decimal
import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import CommandeAchat, LigneCommandeAchat, ReceptionAchat, LigneReceptionAchat
from .forms import CommandeAchatForm, LigneCommandeFormSet, ReceptionAchatForm
from stock.models import LotStock, MouvementStock
from utilisateurs.models import JournalAudit
from utilisateurs.permissions import (
    RoleRequiredMixin, role_required,
    ROLES_ACHAT_LECTURE, ROLES_ACHAT_ECRITURE
)
from medicaments.models import Medicament
from partenaires.models import Fournisseur

class CommandeAchatListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_ACHAT_LECTURE
    model = CommandeAchat
    template_name = 'achats/commande_list.html'
    context_object_name = 'commandes'
    paginate_by = 10

    def get_queryset(self):
        qs = CommandeAchat.objects.select_related('fournisseur', 'cree_par').prefetch_related('lignes').all()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(numero_commande__icontains=q) |
                Q(fournisseur__nom_ou_raison_sociale__icontains=q)
            )
        statut = self.request.GET.get('statut')
        if statut:
            qs = qs.filter(statut=statut)
            
        fournisseur_id = self.request.GET.get('fournisseur')
        if fournisseur_id:
            qs = qs.filter(fournisseur_id=fournisseur_id)

        return qs.order_by('-date_creation')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['statuts'] = CommandeAchat.StatutCommande.choices
        context['fournisseurs'] = Fournisseur.objects.all().order_by('nom_ou_raison_sociale')
        
        all_cmds = CommandeAchat.objects.all()
        context['total_commandes'] = all_cmds.count()
        context['total_en_cours'] = all_cmds.filter(statut__in=['COMMANDEE', 'PARTIELLEMENT_RECUE']).count()
        context['total_recues'] = all_cmds.filter(statut='ENTIEREMENT_RECUE').count()
        return context


class CommandeAchatDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = ROLES_ACHAT_LECTURE
    model = CommandeAchat
    template_name = 'achats/commande_detail.html'
    context_object_name = 'commande'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['lignes'] = self.object.lignes.select_related('medicament').all()
        context['receptions'] = self.object.receptions.select_related('receptionnaire').prefetch_related('lignes').all()
        return context


@role_required(*ROLES_ACHAT_ECRITURE)
@transaction.atomic
def commande_achat_create(request):
    """Création d'une commande d'achat avec ses lignes de produits."""
    if request.method == 'POST':
        form = CommandeAchatForm(request.POST)
        formset = LigneCommandeFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            commande = form.save(commit=False)
            commande.cree_par = request.user if request.user.is_authenticated else None
            if not commande.cree_par:
                # Utilisateur fallback pour dev
                from utilisateurs.models import Utilisateur
                commande.cree_par = Utilisateur.objects.filter(is_superuser=True).first()
            commande.save()
            formset.instance = commande
            formset.save()

            messages.success(request, f"La commande {commande.numero_commande} a été enregistrée en brouillon.")
            return redirect('achats:commande_detail', pk=commande.pk)
    else:
        # Pré-sélection fournisseur si passé en GET
        initial_fournisseur = request.GET.get('fournisseur')
        initial = {'fournisseur': initial_fournisseur} if initial_fournisseur else {}
        form = CommandeAchatForm(initial=initial)
        formset = LigneCommandeFormSet()

    return render(request, 'achats/commande_form.html', {
        'form': form,
        'formset': formset,
        'titre_action': "Nouvelle commande d'achat fournisseur",
        'btn_texte': "Créer la commande"
    })


@role_required(*ROLES_ACHAT_ECRITURE)
def commande_valider(request, pk):
    """Passe une commande de l'état BROUILLON à COMMANDEE."""
    commande = get_object_or_404(CommandeAchat, pk=pk)
    if commande.statut == CommandeAchat.StatutCommande.BROUILLON:
        if not commande.lignes.exists():
            messages.error(request, "Impossible de valider une commande sans aucun article.")
            return redirect('achats:commande_detail', pk=pk)
        commande.statut = CommandeAchat.StatutCommande.COMMANDEE
        commande.save()
        messages.success(request, f"La commande {commande.numero_commande} a été transmise/validée.")
    return redirect('achats:commande_detail', pk=pk)


@role_required(*ROLES_ACHAT_ECRITURE)
def commande_annuler(request, pk):
    """Annule une commande si aucune marchandise n'a été réceptionnée."""
    commande = get_object_or_404(CommandeAchat, pk=pk)
    if commande.total_quantite_recue > 0:
        messages.error(request, "Impossible d'annuler une commande qui a déjà des réceptions de stock.")
        return redirect('achats:commande_detail', pk=pk)
    
    commande.statut = CommandeAchat.StatutCommande.ANNULEE
    commande.save()
    messages.warning(request, f"La commande {commande.numero_commande} a été annulée.")
    return redirect('achats:commande_detail', pk=pk)


# ==========================================
# RÉCEPTION DE MARCHANDISES (MODULE F / G)
# ==========================================

@role_required(*ROLES_ACHAT_ECRITURE)
@transaction.atomic
def reception_creer_pour_commande(request, commande_pk):
    """
    RG04 : La commande n'a pas modifié le stock.
    RG05 : Cette réception valide et augmente le stock une seule fois.
    Crée les LotStock et les MouvementStock traçables.
    """
    commande = get_object_or_404(CommandeAchat, pk=commande_pk)
    lignes_a_recevoir = [ligne for ligne in commande.lignes.all() if ligne.reste_a_recevoir > 0]

    if not lignes_a_recevoir:
        messages.info(request, "Tous les articles de cette commande ont déjà été intégralement réceptionnés.")
        return redirect('achats:commande_detail', pk=commande_pk)

    if request.method == 'POST':
        form = ReceptionAchatForm(request.POST)
        if form.is_valid():
            reception = form.save(commit=False)
            reception.commande = commande
            reception.fournisseur = commande.fournisseur
            reception.receptionnaire = request.user if request.user.is_authenticated else commande.cree_par
            reception.save()

            lignes_creees = 0
            for ligne_cmd in lignes_a_recevoir:
                prefix = f"ligne_{ligne_cmd.pk}_"
                qte_str = request.POST.get(f"{prefix}quantite", "0").strip()
                lot_num = request.POST.get(f"{prefix}lot", "").strip()
                date_exp_str = request.POST.get(f"{prefix}peremption", "").strip()
                prix_str = request.POST.get(f"{prefix}prix", str(ligne_cmd.prix_achat_unitaire)).strip()
                date_fab_str = request.POST.get(f"{prefix}fabrication", "").strip()

                try:
                    qte_recue = int(qte_str)
                except ValueError:
                    qte_recue = 0

                if qte_recue <= 0 or not lot_num or not date_exp_str:
                    continue  # Ligne non réceptionnée dans ce bon

                try:
                    date_exp = datetime.datetime.strptime(date_exp_str, '%Y-%m-%d').date()
                except ValueError:
                    messages.error(request, f"Date de péremption invalide pour {ligne_cmd.medicament.nom_commercial}.")
                    return redirect('achats:reception_creer', commande_pk=commande.pk)

                date_fab = None
                if date_fab_str:
                    try:
                        date_fab = datetime.datetime.strptime(date_fab_str, '%Y-%m-%d').date()
                    except ValueError:
                        pass

                prix_achat = Decimal(prix_str) if prix_str else ligne_cmd.prix_achat_unitaire

                # Recherche ou création du Lot de Stock (RG01, RG07)
                lot, created = LotStock.objects.get_or_create(
                    medicament=ligne_cmd.medicament,
                    numero_lot=lot_num,
                    defaults={
                        'fournisseur': commande.fournisseur,
                        'date_fabrication': date_fab,
                        'date_peremption': date_exp,
                        'quantite_initiale': qte_recue,
                        'quantite_restante': qte_recue,
                        'prix_achat_unitaire': prix_achat,
                        'statut': LotStock.StatutLot.ACTIF
                    }
                )

                qte_avant = lot.quantite_restante if not created else 0
                if not created:
                    lot.quantite_initiale += qte_recue
                    lot.quantite_restante += qte_recue
                    lot.save()
                qte_apres = lot.quantite_restante

                # RG09 : Création du mouvement de stock traçable
                MouvementStock.objects.create(
                    lot=lot,
                    type_mouvement=MouvementStock.TypeMouvement.RECEPTION_ACHAT,
                    quantite=qte_recue,
                    quantite_avant=qte_avant,
                    quantite_apres=qte_apres,
                    reference_document=reception.numero_reception,
                    motif=f"Réception BL {reception.numero_bl_fournisseur or 'N/A'} (Cmd {commande.numero_commande})",
                    auteur=reception.receptionnaire
                )

                # Création de la ligne de réception
                LigneReceptionAchat.objects.create(
                    reception=reception,
                    ligne_commande=ligne_cmd,
                    medicament=ligne_cmd.medicament,
                    numero_lot=lot_num,
                    date_fabrication=date_fab,
                    date_peremption=date_exp,
                    quantite_recue=qte_recue,
                    prix_achat_unitaire=prix_achat,
                    lot_stock=lot
                )

                # Mise à jour de la ligne de commande
                ligne_cmd.quantite_recue += qte_recue
                ligne_cmd.save()
                lignes_creees += 1

            if lignes_creees == 0:
                reception.delete()
                messages.warning(request, "Aucun article n'a été renseigné pour cette réception.")
                return redirect('achats:commande_detail', pk=commande_pk)

            # Mise à jour du statut global de la commande
            commande.recalculer_statut_reception()

            # Enregistrement audit
            JournalAudit.objects.create(
                utilisateur=reception.receptionnaire,
                action=JournalAudit.Action.RECEPTION_ACHAT,
                entite="ReceptionAchat",
                entite_id=reception.numero_reception,
                description=f"Réception de {lignes_creees} référence(s) pour la commande {commande.numero_commande}."
            )

            messages.success(
                request,
                f"Bon de réception {reception.numero_reception} validé avec succès ! Les stocks ont été augmentés."
            )
            return redirect('achats:reception_detail', pk=reception.pk)
    else:
        form = ReceptionAchatForm()

    return render(request, 'achats/reception_form.html', {
        'commande': commande,
        'lignes_a_recevoir': lignes_a_recevoir,
        'form': form
    })


class ReceptionAchatDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = ROLES_ACHAT_LECTURE
    model = ReceptionAchat
    template_name = 'achats/reception_detail.html'
    context_object_name = 'reception'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['lignes'] = self.object.lignes.select_related('medicament', 'lot_stock').all()
        return context


class ReceptionAchatListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_ACHAT_LECTURE
    model = ReceptionAchat
    template_name = 'achats/reception_list.html'
    context_object_name = 'receptions'
    paginate_by = 10

    def get_queryset(self):
        qs = ReceptionAchat.objects.select_related('fournisseur', 'commande', 'receptionnaire').prefetch_related('lignes').all()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(numero_reception__icontains=q) |
                Q(numero_bl_fournisseur__icontains=q) |
                Q(fournisseur__nom_ou_raison_sociale__icontains=q)
            )
        return qs.order_by('-date_reception')
