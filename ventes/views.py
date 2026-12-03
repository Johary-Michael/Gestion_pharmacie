import csv
from decimal import Decimal
import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import ListView, DetailView
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse, HttpResponse
from django.utils import timezone

from .models import Vente, LigneVente, RetourVente, LigneRetourVente
from .forms import RetourVenteForm
from medicaments.models import Medicament, Categorie
from stock.models import LotStock, MouvementStock
from partenaires.models import Client
from utilisateurs.models import JournalAudit, Utilisateur
from utilisateurs.permissions import (
    RoleRequiredMixin, role_required,
    ROLES_VENTE, ROLES_VENTE_LECTURE
)


@role_required(*ROLES_VENTE)
def pos_view(request):
    """Interface de Caisse / Point de Vente (Module H)."""
    # Récupération du panier en session
    panier = request.session.get('panier', {})

    # Médicaments vendables (statut ACTIF)
    qs_meds = Medicament.objects.filter(statut=Medicament.StatutMedicament.ACTIF).select_related('categorie')

    # Recherche
    q = request.GET.get('q', '').strip()
    if q:
        qs_meds = qs_meds.filter(
            Q(nom_commercial__icontains=q) |
            Q(denomination_commune__icontains=q) |
            Q(code_barres__iexact=q)
        )

    # Filtre par catégorie
    cat_id = request.GET.get('categorie')
    if cat_id:
        qs_meds = qs_meds.filter(categorie_id=cat_id)

    # Calculs du panier
    panier_lignes = []
    total_panier = Decimal('0.00')
    total_articles = 0

    for item_key, item in panier.items():
        st = Decimal(str(item['sous_total']))
        total_panier += st
        total_articles += int(item['quantite'])
        panier_lignes.append(item)

    categories = Categorie.objects.all().order_by('nom')
    clients = Client.objects.filter(est_actif=True).order_by('nom')

    context = {
        'medicaments': qs_meds[:30],
        'categories': categories,
        'clients': clients,
        'panier_lignes': panier_lignes,
        'total_panier': total_panier,
        'total_articles': total_articles,
        'modes_paiement': Vente.ModePaiement.choices,
        'q': q,
        'selected_cat': int(cat_id) if cat_id and cat_id.isdigit() else None
    }
    return render(request, 'ventes/pos.html', context)


@role_required(*ROLES_VENTE)
def panier_ajouter(request):
    """Ajoute un produit au panier en appliquant la règle FEFO."""
    if request.method != 'POST':
        return redirect('ventes:pos')

    med_id = request.POST.get('medicament_id')
    code_barres = request.POST.get('code_barres')
    quantite_voulue = int(request.POST.get('quantite', 1))

    if med_id:
        med = get_object_or_404(Medicament, pk=med_id)
    elif code_barres:
        med = Medicament.objects.filter(code_barres=code_barres.strip(), statut=Medicament.StatutMedicament.ACTIF).first()
        if not med:
            messages.error(request, f"Aucun médicament actif trouvé avec le code-barres '{code_barres}'.")
            return redirect('ventes:pos')
    else:
        messages.error(request, "Veuillez spécifier un médicament.")
        return redirect('ventes:pos')

    # Règle FEFO : sélection automatique du premier lot vendable
    lots_fefo = LotStock.get_lots_disponibles_fefo(med)
    lot_choisi = lots_fefo.first()

    if not lot_choisi or lot_choisi.quantite_restante <= 0:
        messages.error(request, f"Impossible d'ajouter '{med.nom_commercial}' : aucun lot valide ou en stock (RG08).")
        return redirect('ventes:pos')

    panier = request.session.get('panier', {})
    key = str(med.pk)

    qte_actuelle = panier.get(key, {}).get('quantite', 0)
    nouvelle_qte = qte_actuelle + quantite_voulue

    # Vérification que la quantité ne dépasse pas le stock du lot
    if nouvelle_qte > lot_choisi.quantite_restante:
        messages.warning(
            request,
            f"Stock insuffisant sur le lot {lot_choisi.numero_lot} ({lot_choisi.quantite_restante} dispo). Quantité plafonnée."
        )
        nouvelle_qte = lot_choisi.quantite_restante

    prix_u = Decimal(str(med.prix_vente_standard))
    sous_total = prix_u * nouvelle_qte

    panier[key] = {
        'medicament_id': med.pk,
        'nom': med.nom_commercial,
        'forme': med.get_forme_display(),
        'dosage': med.dosage,
        'prix_unitaire': str(prix_u),
        'quantite': nouvelle_qte,
        'lot_id': lot_choisi.pk,
        'numero_lot': lot_choisi.numero_lot,
        'date_peremption': lot_choisi.date_peremption.strftime('%d/%m/%Y'),
        'stock_max_lot': lot_choisi.quantite_restante,
        'sous_total': str(sous_total)
    }

    request.session['panier'] = panier
    request.session.modified = True
    messages.success(request, f"'{med.nom_commercial}' ajouté au panier (Lot FEFO: {lot_choisi.numero_lot}).")
    return redirect('ventes:pos')


@role_required(*ROLES_VENTE)
def panier_modifier(request):
    """Modifie la quantité d'une ligne du panier."""
    if request.method == 'POST':
        med_id = str(request.POST.get('medicament_id'))
        delta = int(request.POST.get('delta', 0))
        quantite_directe = request.POST.get('quantite')

        panier = request.session.get('panier', {})
        if med_id in panier:
            lot = get_object_or_404(LotStock, pk=panier[med_id]['lot_id'])
            if quantite_directe is not None:
                qte = max(1, int(quantite_directe))
            else:
                qte = panier[med_id]['quantite'] + delta

            if qte <= 0:
                del panier[med_id]
            else:
                if qte > lot.quantite_restante:
                    messages.warning(request, f"Stock maximum atteint pour ce lot ({lot.quantite_restante} unités).")
                    qte = lot.quantite_restante
                panier[med_id]['quantite'] = qte
                prix_u = Decimal(str(panier[med_id]['prix_unitaire']))
                panier[med_id]['sous_total'] = str(prix_u * qte)

            request.session['panier'] = panier
            request.session.modified = True

    return redirect('ventes:pos')


@role_required(*ROLES_VENTE)
def panier_supprimer(request, medicament_id):
    """Supprime une ligne du panier."""
    panier = request.session.get('panier', {})
    key = str(medicament_id)
    if key in panier:
        del panier[key]
        request.session['panier'] = panier
        request.session.modified = True
        messages.info(request, "Article retiré du panier.")
    return redirect('ventes:pos')


@role_required(*ROLES_VENTE)
def panier_vider(request):
    """Vide intégralement le panier."""
    request.session['panier'] = {}
    request.session.modified = True
    messages.info(request, "Le panier a été vidé.")
    return redirect('ventes:pos')


@role_required(*ROLES_VENTE)
@transaction.atomic
def vente_valider(request):
    """
    Validation atomique de la vente (RG06, RG07, RG08, RG09, RG12).
    Déduction du stock des lots délivrés et création des mouvements.
    """
    if request.method != 'POST':
        return redirect('ventes:pos')

    panier = request.session.get('panier', {})
    if not panier:
        messages.error(request, "Le panier est vide. Impossible de valider la vente.")
        return redirect('ventes:pos')

    # Données du client
    client_id = request.POST.get('client_id')
    client = Client.objects.filter(pk=client_id).first() if client_id else None
    nom_client = request.POST.get('nom_client_comptoir', '').strip()
    if not nom_client:
        nom_client = client.nom if client else "Client Comptoir"

    # Données de règlement
    mode_paiement = request.POST.get('mode_paiement', Vente.ModePaiement.ESPECES)
    reference_paiement = request.POST.get('reference_paiement', '').strip()
    
    montant_recu_str = request.POST.get('montant_recu', '0').strip()
    try:
        montant_recu = Decimal(montant_recu_str) if montant_recu_str else Decimal('0.00')
    except Exception:
        montant_recu = Decimal('0.00')

    # Calcul du total
    total_vente = Decimal('0.00')
    for item in panier.values():
        total_vente += Decimal(str(item['sous_total']))

    # Monnaie rendue (uniquement en espèces)
    monnaie_rendue = Decimal('0.00')
    if mode_paiement == Vente.ModePaiement.ESPECES and montant_recu >= total_vente:
        monnaie_rendue = montant_recu - total_vente

    # Détermination de l'opérateur caissier
    caissier = request.user if request.user.is_authenticated else None
    if not caissier:
        caissier = Utilisateur.objects.filter(is_superuser=True).first()

    # Création de l'en-tête de vente
    vente = Vente.objects.create(
        client=client,
        nom_client_comptoir=nom_client,
        caissier=caissier,
        montant_total=total_vente,
        montant_recu=montant_recu if montant_recu > 0 else total_vente,
        monnaie_rendue=monnaie_rendue,
        mode_paiement=mode_paiement,
        reference_paiement=reference_paiement,
        statut=Vente.StatutVente.VALIDEE
    )

    # Traitement des lignes et sortie de stock avec verrouillage (select_for_update)
    for item in panier.values():
        lot_id = item['lot_id']
        quantite_vendue = int(item['quantite'])
        prix_unitaire = Decimal(str(item['prix_unitaire']))
        sous_total = Decimal(str(item['sous_total']))

        # Verrouillage du lot en base pour empêcher les accès concurrents
        lot = LotStock.objects.select_for_update().get(pk=lot_id)

        # RG08 : Vérification formelle de péremption
        if lot.est_perime:
            transaction.set_rollback(True)
            messages.error(request, f"Échec de la vente : Le lot {lot.numero_lot} de {lot.medicament.nom_commercial} est périmé !")
            return redirect('ventes:pos')

        # RG07 : Vérification formelle de non-négativité
        if lot.quantite_restante < quantite_vendue:
            transaction.set_rollback(True)
            messages.error(
                request,
                f"Échec : Stock insuffisant pour {lot.medicament.nom_commercial} (Lot {lot.numero_lot}). Reste: {lot.quantite_restante}."
            )
            return redirect('ventes:pos')

        qte_avant = lot.quantite_restante
        lot.quantite_restante -= quantite_vendue
        if lot.quantite_restante == 0:
            lot.statut = LotStock.StatutLot.EPUISE
        lot.save()
        qte_apres = lot.quantite_restante

        # RG06, RG09 : Création du mouvement de stock traçable
        MouvementStock.objects.create(
            lot=lot,
            type_mouvement=MouvementStock.TypeMouvement.SORTIE_VENTE,
            quantite=-quantite_vendue,
            quantite_avant=qte_avant,
            quantite_apres=qte_apres,
            reference_document=vente.numero_vente,
            motif=f"Délivrance au comptoir ({vente.nom_client_comptoir})",
            auteur=caissier
        )

        # RG12 : Création de la ligne de vente avec prix historique figé
        LigneVente.objects.create(
            vente=vente,
            medicament=lot.medicament,
            lot=lot,
            quantite=quantite_vendue,
            prix_unitaire=prix_unitaire,
            sous_total=sous_total
        )

    # Inscription au journal d'audit
    JournalAudit.objects.create(
        utilisateur=caissier,
        action=JournalAudit.Action.VALIDATION_VENTE,
        entite="Vente",
        entite_id=vente.numero_vente,
        description=f"Vente comptoir {vente.numero_vente} d'un montant de {vente.montant_total} Ar ({vente.get_mode_paiement_display()})."
    )

    # Vider le panier en session
    request.session['panier'] = {}
    request.session.modified = True

    messages.success(request, f"Vente {vente.numero_vente} validée avec succès ! Montant : {vente.montant_total} Ar.")
    return redirect('ventes:recu', pk=vente.pk)


class VenteDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = ROLES_VENTE_LECTURE
    model = Vente
    template_name = 'ventes/recu.html'
    context_object_name = 'vente'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['lignes'] = self.object.lignes.select_related('medicament', 'lot').all()
        context['retours'] = self.object.retours.prefetch_related('lignes__medicament', 'lignes__lot').all()
        context['a_des_articles_retournables'] = any(l.quantite_restante_retournable > 0 for l in context['lignes'])
        return context


class VenteListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_VENTE_LECTURE
    model = Vente
    template_name = 'ventes/vente_list.html'
    context_object_name = 'ventes'
    paginate_by = 15

    def get_queryset(self):
        qs = Vente.objects.select_related('caissier', 'client').prefetch_related('lignes', 'retours').all()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(numero_vente__icontains=q) |
                Q(nom_client_comptoir__icontains=q) |
                Q(reference_paiement__icontains=q)
            )

        mode = self.request.GET.get('mode')
        if mode:
            qs = qs.filter(mode_paiement=mode)

        date_str = self.request.GET.get('date')
        if date_str:
            try:
                d = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
                qs = qs.filter(date_vente__date=d)
            except ValueError:
                pass

        return qs.order_by('-date_vente')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        all_ventes = Vente.objects.filter(statut=Vente.StatutVente.VALIDEE)
        today = timezone.now().date()
        ventes_aujourdhui = all_ventes.filter(date_vente__date=today)

        context['recette_jour'] = sum(v.montant_total for v in ventes_aujourdhui)
        context['nombre_ventes_jour'] = ventes_aujourdhui.count()
        context['modes_paiement'] = Vente.ModePaiement.choices
        return context


# =========================================================================
# MODULE I : RETOURS ET ANNULATIONS AVEC OPÉRATIONS COMPENSATOIRES
# =========================================================================

@role_required(*ROLES_VENTE)
def retour_creer_view(request, pk):
    """
    Module I & RG11 : Enregistrement d'un retour ou annulation avec opérations compensatoires.
    - Saisie obligatoire du motif
    - Réintégration dans le LotStock exact d'origine si produit vendable
    - MouvementStock de compensation immuable
    - Mise à jour du statut Vente en ANNULEE si totalité retournée
    - Journal d'audit traçable
    """
    vente = get_object_or_404(Vente, pk=pk)
    lignes_vente = list(vente.lignes.select_related('medicament', 'lot').all())

    # Vérification : Y a-t-il encore des articles retournables ?
    articles_retournables = [l for l in lignes_vente if l.quantite_restante_retournable > 0]
    if not articles_retournables:
        messages.warning(request, f"La vente {vente.numero_vente} a déjà été totalement annulée ou retournée.")
        return redirect('ventes:recu', pk=vente.pk)

    if request.method == 'POST':
        form = RetourVenteForm(request.POST)
        if form.is_valid():
            # Vérification des quantités saisies pour chaque ligne
            items_a_retourner = []
            for ligne in articles_retournables:
                input_name = f"qte_retour_{ligne.pk}"
                raw_qte = request.POST.get(input_name, '0').strip()
                try:
                    qte = int(raw_qte)
                except ValueError:
                    qte = 0

                if qte > 0:
                    if qte > ligne.quantite_restante_retournable:
                        messages.error(
                            request,
                            f"La quantité retournée pour {ligne.medicament.nom_commercial} ({qte}) dépasse le reste retournable ({ligne.quantite_restante_retournable})."
                        )
                        return render(request, 'ventes/retour_form.html', {
                            'vente': vente,
                            'lignes_vente': lignes_vente,
                            'form': form
                        })
                    items_a_retourner.append((ligne, qte))

            if not items_a_retourner:
                messages.error(request, "Veuillez indiquer au moins un article avec une quantité à retourner supérieure à zéro.")
                return render(request, 'ventes/retour_form.html', {
                    'vente': vente,
                    'lignes_vente': lignes_vente,
                    'form': form
                })

            # Opération compensatoire atomique (RG11, RG06, RG09)
            with transaction.atomic():
                retour = form.save(commit=False)
                retour.vente = vente
                # Attribution de l'opérateur connecté ou du caissier de la vente
                operateur = request.user if request.user.is_authenticated else vente.caissier
                if not operateur or not operateur.pk:
                    operateur = Utilisateur.objects.first()
                retour.operateur = operateur
                retour.montant_total_rembourse = Decimal('0.00')
                retour.save()

                total_rembourse = Decimal('0.00')

                for ligne, qte in items_a_retourner:
                    # Verrouillage du lot pour cohérence absolue
                    lot = LotStock.objects.select_for_update().get(pk=ligne.lot.pk)
                    sous_total_rembourse = Decimal(str(ligne.prix_unitaire)) * qte
                    total_rembourse += sous_total_rembourse

                    # Réintégration en stock si éligible (produit intact et non avarié)
                    if retour.remis_en_stock:
                        qte_avant = lot.quantite_restante
                        lot.quantite_restante += qte
                        lot.save()

                        # Mouvement compensatoire d'entrée (Module I & RG06/RG09)
                        MouvementStock.objects.create(
                            lot=lot,
                            type_mouvement=MouvementStock.TypeMouvement.RETOUR_CLIENT,
                            quantite=qte,
                            quantite_avant=qte_avant,
                            quantite_apres=lot.quantite_restante,
                            reference_document=retour.numero_retour,
                            motif=f"Retour client {retour.numero_retour} - Vente {vente.numero_vente} : {retour.motif[:150]}",
                            auteur=operateur
                        )
                    else:
                        # Si le produit n'est pas remis en stock (avarié, dégradé), on trace un mouvement de perte
                        MouvementStock.objects.create(
                            lot=lot,
                            type_mouvement=MouvementStock.TypeMouvement.CASSE_PERTE,
                            quantite=0,  # Le stock vendable n'augmente pas
                            quantite_avant=lot.quantite_restante,
                            quantite_apres=lot.quantite_restante,
                            reference_document=retour.numero_retour,
                            motif=f"Retour non réintégré (produit endommagé/périmé) {retour.numero_retour} : {retour.motif[:150]}",
                            auteur=operateur
                        )

                    # Ligne de retour individuelle
                    LigneRetourVente.objects.create(
                        retour=retour,
                        ligne_vente=ligne,
                        medicament=ligne.medicament,
                        lot=lot,
                        quantite_retournee=qte,
                        prix_unitaire=ligne.prix_unitaire,
                        sous_total=sous_total_rembourse,
                        remis_en_stock=retour.remis_en_stock
                    )

                # Mise à jour du total remboursé
                retour.montant_total_rembourse = total_rembourse
                retour.save()

                # Vérification : si tous les articles de la vente sont désormais retournés, on marque la vente comme ANNULEE
                lignes_apres = vente.lignes.all()
                if all(l.quantite_restante_retournable <= 0 for l in lignes_apres):
                    vente.statut = Vente.StatutVente.ANNULEE
                    vente.save()
                    action_audit = JournalAudit.Action.RETOUR_PRODUIT
                    desc_audit = f"Annulation complète de la vente {vente.numero_vente} via {retour.numero_retour}. Montant remboursé: {total_rembourse} Ar."
                else:
                    action_audit = JournalAudit.Action.RETOUR_PRODUIT
                    desc_audit = f"Retour partiel {retour.numero_retour} sur la vente {vente.numero_vente}. Montant remboursé: {total_rembourse} Ar."

                # Traçabilité dans le journal d'audit (RG09)
                JournalAudit.objects.create(
                    utilisateur=operateur,
                    action=action_audit,
                    entite="RetourVente",
                    entite_id=retour.numero_retour,
                    description=f"{desc_audit} Motif: {retour.motif}"
                )

            messages.success(
                request,
                f"Le bon de retour {retour.numero_retour} a été enregistré avec succès ! Montant remboursé : {retour.montant_total_rembourse} Ar."
            )
            return redirect('ventes:retour_detail', pk=retour.pk)
    else:
        # Pré-remplissage avec annulation complète par défaut si demandée
        initial_mode = vente.mode_paiement
        form = RetourVenteForm(initial={
            'mode_remboursement': initial_mode,
            'type_retour': RetourVente.TypeRetour.ANNULATION_COMPLETE,
            'remis_en_stock': True,
        })

    return render(request, 'ventes/retour_form.html', {
        'vente': vente,
        'lignes_vente': lignes_vente,
        'form': form
    })


class RetourDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = ROLES_VENTE_LECTURE
    model = RetourVente
    template_name = 'ventes/retour_detail.html'
    context_object_name = 'retour'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['lignes'] = self.object.lignes.select_related('medicament', 'lot').all()
        return context


class RetourListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_VENTE_LECTURE
    model = RetourVente
    template_name = 'ventes/retour_list.html'
    context_object_name = 'retours'
    paginate_by = 15

    def get_queryset(self):
        qs = RetourVente.objects.select_related('vente', 'operateur').prefetch_related('lignes').all()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(numero_retour__icontains=q) |
                Q(vente__numero_vente__icontains=q) |
                Q(motif__icontains=q)
            )
        start = self.request.GET.get('start')
        end = self.request.GET.get('end')
        if start:
            try:
                start_date = datetime.datetime.strptime(start, '%Y-%m-%d').date()
                qs = qs.filter(date_retour__date__gte=start_date)
            except ValueError:
                pass
        if end:
            try:
                end_date = datetime.datetime.strptime(end, '%Y-%m-%d').date()
                qs = qs.filter(date_retour__date__lte=end_date)
            except ValueError:
                pass
        return qs.order_by('-date_retour')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        total_remb = sum(r.montant_total_rembourse for r in RetourVente.objects.all())
        context['total_remboursements'] = total_remb
        context['nombre_retours'] = RetourVente.objects.count()
        context['start'] = self.request.GET.get('start', '')
        context['end'] = self.request.GET.get('end', '')
        context['q'] = self.request.GET.get('q', '').strip()
        return context


@role_required(*ROLES_VENTE_LECTURE)
def retour_export_csv(request):
    """Export filtré des retours et annulations en fichier CSV (Module I)."""
    qs = RetourVente.objects.select_related('vente', 'operateur').prefetch_related('lignes').all()
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(numero_retour__icontains=q) |
            Q(vente__numero_vente__icontains=q) |
            Q(motif__icontains=q)
        )
    start = request.GET.get('start')
    end = request.GET.get('end')
    if start:
        try:
            start_date = datetime.datetime.strptime(start, '%Y-%m-%d').date()
            qs = qs.filter(date_retour__date__gte=start_date)
        except ValueError:
            pass
    if end:
        try:
            end_date = datetime.datetime.strptime(end, '%Y-%m-%d').date()
            qs = qs.filter(date_retour__date__lte=end_date)
        except ValueError:
            pass
    qs = qs.order_by('-date_retour')

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="retours_{timezone.now().strftime("%Y%m%d_%H%M%S")}.csv"'
    
    # BOM pour compatibilité Excel
    response.write('\ufeff'.encode('utf-8'))
    writer = csv.writer(response, delimiter=';')
    writer.writerow([
        'Numéro Retour', 'Date Retour', 'Numéro Vente', 'Opérateur', 'Type Opération',
        'Motif', 'Montant Remboursé (Ar)', 'Mode Remboursement', 'Réintégré au Stock'
    ])
    for r in qs:
        writer.writerow([
            r.numero_retour,
            r.date_retour.strftime('%d/%m/%Y %H:%M'),
            r.vente.numero_vente if r.vente else '',
            r.operateur.get_full_name() or r.operateur.username if r.operateur else '',
            r.get_type_retour_display(),
            r.motif,
            f"{r.montant_total_rembourse:.2f}",
            r.get_mode_remboursement_display() if hasattr(r, 'get_mode_remboursement_display') else r.mode_remboursement,
            'Oui' if r.remis_en_stock else 'Non'
        ])
    return response


