import io
from decimal import Decimal
import datetime
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.pdfgen import canvas

# Couleurs de la charte PharmaGest
TEAL = colors.HexColor("#0d9488")
DARK_TEAL = colors.HexColor("#115e59")
LIGHT_TEAL = colors.HexColor("#f0fdfa")
SLATE = colors.HexColor("#1e293b")
MUTED = colors.HexColor("#64748b")
LIGHT_GRAY = colors.HexColor("#f8fafc")
BORDER_GRAY = colors.HexColor("#e2e8f0")
DANGER = colors.HexColor("#dc2626")
WARNING = colors.HexColor("#d97706")


class NumberedCanvas(canvas.Canvas):
    """Ajoute une numérotation des pages dynamique 'Page X sur Y' et le pied de page PharmaGest."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            super().showPage()
        super().save()

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(MUTED)
        
        # Ligne de séparation de bas de page
        self.setStrokeColor(BORDER_GRAY)
        self.setLineWidth(0.5)
        self.line(1.5 * cm, 1.8 * cm, A4[0] - 1.5 * cm, 1.8 * cm)

        # Mentions légales & Pagination
        texte_gauche = "PharmaGest - Système Intégré de Gestion Pharmaceutique"
        texte_droite = f"Page {self._pageNumber} sur {page_count}"
        self.drawString(1.5 * cm, 1.2 * cm, texte_gauche)
        self.drawRightString(A4[0] - 1.5 * cm, 1.2 * cm, texte_droite)
        self.restoreState()


def get_pharma_styles():
    """Génère les styles de paragraphes harmonisés."""
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name='PharmaTitle',
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=22,
        textColor=SLATE
    ))
    styles.add(ParagraphStyle(
        name='PharmaSubTitle',
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=MUTED
    ))
    styles.add(ParagraphStyle(
        name='PharmaSectionTitle',
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=14,
        textColor=SLATE
    ))
    styles.add(ParagraphStyle(
        name='PharmaDocRef',
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=TEAL,
        alignment=2 # Right
    ))
    styles.add(ParagraphStyle(
        name='PharmaTableHeader',
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.white,
        alignment=0
    ))
    styles.add(ParagraphStyle(
        name='PharmaTableHeaderRight',
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.white,
        alignment=2
    ))
    styles.add(ParagraphStyle(
        name='PharmaTableCell',
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=SLATE
    ))
    styles.add(ParagraphStyle(
        name='PharmaTableCellBold',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=SLATE
    ))
    styles.add(ParagraphStyle(
        name='PharmaTableCellRight',
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=SLATE,
        alignment=2
    ))
    return styles


def _generer_entete_document(titre_doc, ref_doc, date_doc=None):
    """En-tête standardisé pour tous les documents PDF officiels."""
    styles = get_pharma_styles()
    date_str = (date_doc or timezone.now()).strftime("%d/%m/%Y à %H:%M")

    header_data = [
        [
            Paragraph("<b>PharmaGest</b><br/><font size='8' color='#64748b'>Gestion Pharmaceutique &bull; Madagascar</font>", styles['PharmaTableCellBold']),
            Paragraph(f"<b>{titre_doc}</b><br/><font size='9' color='#0d9488'>{ref_doc}</font><br/><font size='8' color='#64748b'>Émis le : {date_str}</font>", styles['PharmaDocRef'])
        ]
    ]

    table_header = Table(header_data, colWidths=[9 * cm, 8.5 * cm])
    table_header.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
    ]))
    return table_header


# =========================================================================
# 1. REÇU / FACTURE DE VENTE PDF (MODULE K)
# =========================================================================
def generer_recu_vente_pdf(vente):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm
    )

    styles = get_pharma_styles()
    elements = []

    # En-tête
    elements.append(_generer_entete_document("REÇU DE VENTE", vente.numero_vente, vente.date_vente))
    elements.append(Spacer(1, 15))
    elements.append(HRFlowable(width="100%", thickness=1, color=BORDER_GRAY, spaceBefore=0, spaceAfter=15))

    # Métadonnées client & caissier
    meta_data = [
        [
            Paragraph(f"<b>Client :</b> {vente.nom_client_comptoir}", styles['PharmaTableCell']),
            Paragraph(f"<b>Caissier :</b> {vente.caissier.username}", styles['PharmaTableCell']),
            Paragraph(f"<b>Règlement :</b> {vente.get_mode_paiement_display()}", styles['PharmaTableCell'])
        ]
    ]
    t_meta = Table(meta_data, colWidths=[6.5 * cm, 5.5 * cm, 5.5 * cm])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_GRAY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(t_meta)
    elements.append(Spacer(1, 15))

    # Tableau des articles
    table_data = [
        [
            Paragraph("Médicament / Forme", styles['PharmaTableHeader']),
            Paragraph("N° Lot (FEFO)", styles['PharmaTableHeader']),
            Paragraph("Péremption", styles['PharmaTableHeader']),
            Paragraph("Qté", styles['PharmaTableHeaderRight']),
            Paragraph("P.U (Ar)", styles['PharmaTableHeaderRight']),
            Paragraph("Sous-Total (Ar)", styles['PharmaTableHeaderRight']),
        ]
    ]

    for ligne in vente.lignes.all():
        table_data.append([
            Paragraph(f"<b>{ligne.medicament.nom_commercial}</b><br/><font size='7' color='#64748b'>{ligne.medicament.get_forme_display()}</font>", styles['PharmaTableCell']),
            Paragraph(f"<font color='#0d9488'>{ligne.lot.numero_lot}</font>", styles['PharmaTableCell']),
            Paragraph(ligne.lot.date_peremption.strftime('%d/%m/%Y'), styles['PharmaTableCell']),
            Paragraph(str(ligne.quantite), styles['PharmaTableCellRight']),
            Paragraph(f"{ligne.prix_unitaire:,.2f}", styles['PharmaTableCellRight']),
            Paragraph(f"<b>{ligne.sous_total:,.2f}</b>", styles['PharmaTableCellRight']),
        ])

    t_articles = Table(table_data, colWidths=[5 * cm, 3 * cm, 2.5 * cm, 1.5 * cm, 2.5 * cm, 3 * cm])
    t_articles.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), TEAL),
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_articles)
    elements.append(Spacer(1, 10))

    # Bloc Totaux
    totaux_data = [
        ["", Paragraph("<b>Total Général :</b>", styles['PharmaTableCellRight']), Paragraph(f"<b>{vente.montant_total:,.2f} Ar</b>", styles['PharmaTableCellRight'])],
        ["", Paragraph("Montant Versé :", styles['PharmaTableCellRight']), Paragraph(f"{vente.montant_recu:,.2f} Ar", styles['PharmaTableCellRight'])],
        ["", Paragraph("Monnaie Rendue :", styles['PharmaTableCellRight']), Paragraph(f"{vente.monnaie_rendue:,.2f} Ar", styles['PharmaTableCellRight'])],
    ]
    t_totaux = Table(totaux_data, colWidths=[10.5 * cm, 4 * cm, 3 * cm])
    t_totaux.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 3),
        ('LINEBELOW', (1, 0), (2, 0), 1, TEAL),
    ]))
    elements.append(t_totaux)

    doc.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================================
# 2. BON DE COMMANDE FOURNISSEUR PDF (MODULE K)
# =========================================================================
def generer_bon_commande_pdf(commande):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm
    )

    styles = get_pharma_styles()
    elements = []

    elements.append(_generer_entete_document("BON DE COMMANDE", commande.numero_commande, commande.date_creation))
    elements.append(Spacer(1, 15))
    elements.append(HRFlowable(width="100%", thickness=1, color=BORDER_GRAY, spaceBefore=0, spaceAfter=15))

    # Fournisseur Info
    f = commande.fournisseur
    info_data = [
        [
            Paragraph(f"<b>DESTINATAIRE (FOURNISSEUR) :</b><br/><b>{f.nom_ou_raison_sociale}</b><br/>Contact : {f.contact_principal or 'N/A'}<br/>Tél : {f.telephone}<br/>NIF : {f.numero_fiscal or 'N/A'}", styles['PharmaTableCell']),
            Paragraph(f"<b>DÉTAILS COMMANDE :</b><br/>Statut : {commande.get_statut_display()}<br/>Date d'émission : {commande.date_commande.strftime('%d/%m/%Y')}<br/>Créé par : {commande.cree_par.username}", styles['PharmaTableCell']),
        ]
    ]
    t_info = Table(info_data, colWidths=[9 * cm, 8.5 * cm])
    t_info.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_GRAY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(t_info)
    elements.append(Spacer(1, 15))

    # Table articles
    table_data = [
        [
            Paragraph("Désignation Médicament", styles['PharmaTableHeader']),
            Paragraph("Catégorie", styles['PharmaTableHeader']),
            Paragraph("Forme", styles['PharmaTableHeader']),
            Paragraph("Qté Commandée", styles['PharmaTableHeaderRight']),
            Paragraph("Prix Réf. (Ar)", styles['PharmaTableHeaderRight']),
            Paragraph("Total Ligne (Ar)", styles['PharmaTableHeaderRight']),
        ]
    ]

    for ligne in commande.lignes.all():
        table_data.append([
            Paragraph(f"<b>{ligne.medicament.nom_commercial}</b>", styles['PharmaTableCell']),
            Paragraph(ligne.medicament.categorie.nom, styles['PharmaTableCell']),
            Paragraph(ligne.medicament.get_forme_display(), styles['PharmaTableCell']),
            Paragraph(f"<b>{ligne.quantite_commandee}</b>", styles['PharmaTableCellRight']),
            Paragraph(f"{ligne.prix_achat_unitaire:,.2f}", styles['PharmaTableCellRight']),
            Paragraph(f"<b>{ligne.sous_total:,.2f}</b>", styles['PharmaTableCellRight']),
        ])

    t_articles = Table(table_data, colWidths=[5 * cm, 3 * cm, 2.5 * cm, 2.5 * cm, 2 * cm, 2.5 * cm])
    t_articles.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), TEAL),
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_articles)
    elements.append(Spacer(1, 10))

    # Total & Signature
    tot_data = [
        ["", Paragraph("<b>MONTANT TOTAL ESTIMÉ :</b>", styles['PharmaTableCellRight']), Paragraph(f"<b>{commande.montant_total:,.2f} Ar</b>", styles['PharmaTableCellRight'])]
    ]
    t_tot = Table(tot_data, colWidths=[10 * cm, 4.5 * cm, 3 * cm])
    t_tot.setStyle(TableStyle([
        ('LINEBELOW', (1, 0), (2, 0), 1, TEAL),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t_tot)
    elements.append(Spacer(1, 30))

    # Cadre signatures
    sig_data = [
        [Paragraph("<b>Visa Responsable Achats :</b>", styles['PharmaTableCell']), Paragraph("<b>Accusé Réception Fournisseur :</b>", styles['PharmaTableCell'])],
        [Spacer(1, 40), Spacer(1, 40)]
    ]
    t_sig = Table(sig_data, colWidths=[9 * cm, 8.5 * cm])
    elements.append(t_sig)

    doc.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================================
# 3. BON DE RÉCEPTION DE MARCHANDISES PDF (MODULE K)
# =========================================================================
def generer_bon_reception_pdf(reception):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm
    )

    styles = get_pharma_styles()
    elements = []

    elements.append(_generer_entete_document("BON DE RÉCEPTION DE MARCHANDISES", reception.numero_reception, reception.date_reception))
    elements.append(Spacer(1, 15))
    elements.append(HRFlowable(width="100%", thickness=1, color=BORDER_GRAY, spaceBefore=0, spaceAfter=15))

    # Détails livraison
    cmd_ref = reception.commande.numero_commande if reception.commande else "Achat direct sans bon"
    info_data = [
        [
            Paragraph(f"<b>Fournisseur :</b> {reception.fournisseur.nom_ou_raison_sociale}<br/><b>N° BL Fournisseur :</b> {reception.numero_bl_fournisseur or 'N/A'}", styles['PharmaTableCell']),
            Paragraph(f"<b>Commande associée :</b> {cmd_ref}<br/><b>Réceptionné par :</b> {reception.receptionnaire.username}", styles['PharmaTableCell']),
        ]
    ]
    t_info = Table(info_data, colWidths=[9 * cm, 8.5 * cm])
    t_info.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_GRAY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(t_info)
    elements.append(Spacer(1, 15))

    # Table articles et lots réceptionnés
    table_data = [
        [
            Paragraph("Médicament", styles['PharmaTableHeader']),
            Paragraph("N° Lot Créé", styles['PharmaTableHeader']),
            Paragraph("Date Péremption", styles['PharmaTableHeader']),
            Paragraph("Qté Reçue", styles['PharmaTableHeaderRight']),
            Paragraph("Prix Achat (Ar)", styles['PharmaTableHeaderRight']),
            Paragraph("Total (Ar)", styles['PharmaTableHeaderRight']),
        ]
    ]

    for ligne in reception.lignes.all():
        table_data.append([
            Paragraph(f"<b>{ligne.medicament.nom_commercial}</b>", styles['PharmaTableCell']),
            Paragraph(f"<font color='#0d9488'><b>{ligne.numero_lot}</b></font>", styles['PharmaTableCell']),
            Paragraph(ligne.date_peremption.strftime('%d/%m/%Y'), styles['PharmaTableCell']),
            Paragraph(f"<b>{ligne.quantite_recue}</b>", styles['PharmaTableCellRight']),
            Paragraph(f"{ligne.prix_achat_unitaire:,.2f}", styles['PharmaTableCellRight']),
            Paragraph(f"<b>{ligne.sous_total:,.2f}</b>", styles['PharmaTableCellRight']),
        ])

    t_articles = Table(table_data, colWidths=[5 * cm, 3 * cm, 2.5 * cm, 2 * cm, 2.5 * cm, 2.5 * cm])
    t_articles.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), TEAL),
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_articles)
    elements.append(Spacer(1, 10))

    tot_data = [
        ["", Paragraph("<b>TOTAL MARCHANDISES RÉCEPTIONNÉES :</b>", styles['PharmaTableCellRight']), Paragraph(f"<b>{reception.montant_total:,.2f} Ar</b>", styles['PharmaTableCellRight'])]
    ]
    t_tot = Table(tot_data, colWidths=[10 * cm, 4.5 * cm, 3 * cm])
    t_tot.setStyle(TableStyle([
        ('LINEBELOW', (1, 0), (2, 0), 1, TEAL),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t_tot)

    doc.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================================
# 4. RAPPORT DE STOCK VALORISÉ PDF (MODULE K)
# =========================================================================
def generer_rapport_stock_pdf():
    from medicaments.models import Medicament
    from stock.models import LotStock

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm
    )

    styles = get_pharma_styles()
    elements = []

    elements.append(_generer_entete_document("RAPPORT INVENTAIRE & VALORISATION DES STOCKS", "STOCK-ACTUEL"))
    elements.append(Spacer(1, 15))
    elements.append(HRFlowable(width="100%", thickness=1, color=BORDER_GRAY, spaceBefore=0, spaceAfter=15))

    meds = Medicament.objects.filter(statut=Medicament.StatutMedicament.ACTIF).prefetch_related('lots').order_by('nom_commercial')
    
    table_data = [
        [
            Paragraph("Médicament", styles['PharmaTableHeader']),
            Paragraph("Forme & Dosage", styles['PharmaTableHeader']),
            Paragraph("Stock Dispo", styles['PharmaTableHeaderRight']),
            Paragraph("Seuil", styles['PharmaTableHeaderRight']),
            Paragraph("Prix Achat", styles['PharmaTableHeaderRight']),
            Paragraph("Valeur Stock (Ar)", styles['PharmaTableHeaderRight']),
        ]
    ]

    valeur_totale_stock = Decimal('0.00')
    total_unites = 0

    for m in meds:
        qte = m.stock_total_disponible
        valeur = Decimal(qte) * m.prix_achat_reference
        valeur_totale_stock += valeur
        total_unites += qte

        # Alerte visuelle si sous le seuil
        statut_stock = f"<b>{qte}</b>"
        if qte <= 0:
            statut_stock = f"<font color='#dc2626'><b>0 (Rupture)</b></font>"
        elif qte <= m.seuil_alerte:
            statut_stock = f"<font color='#d97706'><b>{qte} (Alerte)</b></font>"

        table_data.append([
            Paragraph(f"<b>{m.nom_commercial}</b><br/><font size='7' color='#64748b'>{m.categorie.nom}</font>", styles['PharmaTableCell']),
            Paragraph(f"{m.get_forme_display()}<br/>{m.dosage or ''}", styles['PharmaTableCell']),
            Paragraph(statut_stock, styles['PharmaTableCellRight']),
            Paragraph(str(m.seuil_alerte), styles['PharmaTableCellRight']),
            Paragraph(f"{m.prix_achat_reference:,.2f}", styles['PharmaTableCellRight']),
            Paragraph(f"<b>{valeur:,.2f}</b>", styles['PharmaTableCellRight']),
        ])

    t_stock = Table(table_data, colWidths=[5 * cm, 3 * cm, 2.5 * cm, 1.5 * cm, 2.5 * cm, 3 * cm])
    t_stock.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), DARK_TEAL),
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t_stock)
    elements.append(Spacer(1, 10))

    tot_data = [
        ["", Paragraph("<b>VALORISATION GLOBALE DU STOCK :</b>", styles['PharmaTableCellRight']), Paragraph(f"<b>{valeur_totale_stock:,.2f} Ar</b>", styles['PharmaTableCellRight'])]
    ]
    t_tot = Table(tot_data, colWidths=[9.5 * cm, 5 * cm, 3 * cm])
    t_tot.setStyle(TableStyle([
        ('LINEBELOW', (1, 0), (2, 0), 1, DARK_TEAL),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t_tot)

    doc.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================================
# 5. RAPPORT DES PRODUITS PROCHES DE LA PÉREMPTION PDF (MODULE K)
# =========================================================================
def generer_rapport_peremptions_pdf():
    from stock.models import LotStock
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm
    )

    styles = get_pharma_styles()
    elements = []

    elements.append(_generer_entete_document("RAPPORT DES LOTS & RISQUES DE PÉREMPTION", "PEREMPTIONS-30/90J"))
    elements.append(Spacer(1, 15))
    elements.append(HRFlowable(width="100%", thickness=1, color=BORDER_GRAY, spaceBefore=0, spaceAfter=15))

    today = datetime.date.today()
    limite_90j = today + datetime.timedelta(days=90)

    # Récupération des lots en stock avec quantité > 0 expirant bientôt ou déjà périmés
    lots = LotStock.objects.filter(
        quantite_restante__gt=0,
        date_peremption__lte=limite_90j
    ).select_related('medicament', 'fournisseur').order_by('date_peremption')

    table_data = [
        [
            Paragraph("Médicament", styles['PharmaTableHeader']),
            Paragraph("N° Lot", styles['PharmaTableHeader']),
            Paragraph("Fournisseur", styles['PharmaTableHeader']),
            Paragraph("Date Péremption", styles['PharmaTableHeader']),
            Paragraph("Statut / Délai", styles['PharmaTableHeader']),
            Paragraph("Quantité", styles['PharmaTableHeaderRight']),
        ]
    ]

    for lot in lots:
        jours = lot.jours_avant_peremption
        if jours < 0:
            statut_txt = f"<font color='#dc2626'><b>PÉRIMÉ ({abs(jours)}j)</b></font>"
        elif jours <= 30:
            statut_txt = f"<font color='#dc2626'><b>Critique ({jours}j)</b></font>"
        else:
            statut_txt = f"<font color='#d97706'>Alerte ({jours}j)</font>"

        table_data.append([
            Paragraph(f"<b>{lot.medicament.nom_commercial}</b>", styles['PharmaTableCell']),
            Paragraph(f"<font color='#0d9488'><b>{lot.numero_lot}</b></font>", styles['PharmaTableCell']),
            Paragraph(lot.fournisseur.nom_ou_raison_sociale if lot.fournisseur else "—", styles['PharmaTableCell']),
            Paragraph(lot.date_peremption.strftime('%d/%m/%Y'), styles['PharmaTableCell']),
            Paragraph(statut_txt, styles['PharmaTableCell']),
            Paragraph(f"<b>{lot.quantite_restante}</b>", styles['PharmaTableCellRight']),
        ])

    t_per = Table(table_data, colWidths=[5 * cm, 3 * cm, 3 * cm, 2.5 * cm, 2.5 * cm, 1.5 * cm])
    t_per.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), DARK_TEAL),
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t_per)

    doc.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()


# =========================================================================
# 6. BON D'AVOIR / REÇU DE RETOUR OFFICIEL PDF (MODULE I & K)
# =========================================================================
def generer_bon_avoir_pdf(retour):
    """Génère le Bon d'Avoir / Reçu de Retour officiel en PDF."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm
    )
    styles = get_pharma_styles()
    elements = []

    # En-tête officiel
    elements.append(_generer_entete_document("BON D'AVOIR / RETOUR PRODUIT", retour.numero_retour, retour.date_retour))
    elements.append(Spacer(1, 15))

    # Bloc informations de l'opération
    stock_status_txt = "Réintégré au stock vendable" if retour.remis_en_stock else "Mis au rebut (non réintégré)"
    info_data = [
        [
            Paragraph("<b>INFORMATIONS TRANSACTION :</b>", styles['PharmaTableCellBold']),
            Paragraph("<b>DÉTAILS DU REMBOURSEMENT :</b>", styles['PharmaTableCellBold'])
        ],
        [
            Paragraph(f"Vente d'origine : <b>{retour.vente.numero_vente}</b><br/>"
                      f"Date vente : {retour.vente.date_vente.strftime('%d/%m/%Y %H:%M')}<br/>"
                      f"Client : {retour.vente.nom_client_comptoir}<br/>"
                      f"Opérateur : {retour.operateur.username}", styles['PharmaTableCell']),
            Paragraph(f"Type d'opération : <b>{retour.get_type_retour_display()}</b><br/>"
                      f"Mode remboursement : <b>{retour.get_mode_remboursement_display()}</b><br/>"
                      f"Impact stock : <b>{stock_status_txt}</b>", styles['PharmaTableCell'])
        ]
    ]
    t_info = Table(info_data, colWidths=[9 * cm, 8.5 * cm])
    t_info.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_GRAY),
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('PADDING', (0, 0), (-1, -1), 8),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(t_info)
    elements.append(Spacer(1, 10))

    # Motif obligatoire
    motif_data = [
        [Paragraph(f"<b>Motif officiel :</b> {retour.motif}", styles['PharmaTableCell'])]
    ]
    t_motif = Table(motif_data, colWidths=[17.5 * cm])
    t_motif.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#fff1f2")),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#fecdd3")),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(t_motif)
    elements.append(Spacer(1, 15))

    # Tableau des articles retournés
    elements.append(Paragraph("<b>ARTICLES RETOURNÉS & REMBOURSÉS (OPÉRATION COMPENSATOIRE RG11)</b>", styles['PharmaSectionTitle']))
    elements.append(Spacer(1, 5))

    table_data = [
        [
            Paragraph("Médicament", styles['PharmaTableHeader']),
            Paragraph("N° Lot", styles['PharmaTableHeader']),
            Paragraph("Péremption", styles['PharmaTableHeader']),
            Paragraph("Qté Retournée", styles['PharmaTableHeaderRight']),
            Paragraph("P.U Remboursé", styles['PharmaTableHeaderRight']),
            Paragraph("Sous-Total", styles['PharmaTableHeaderRight']),
        ]
    ]

    for ligne in retour.lignes.select_related('medicament', 'lot').all():
        table_data.append([
            Paragraph(f"<b>{ligne.medicament.nom_commercial}</b>", styles['PharmaTableCell']),
            Paragraph(f"<font color='#0d9488'><b>{ligne.lot.numero_lot}</b></font>", styles['PharmaTableCell']),
            Paragraph(ligne.lot.date_peremption.strftime('%d/%m/%Y'), styles['PharmaTableCell']),
            Paragraph(f"<b>{ligne.quantite_retournee}</b>", styles['PharmaTableCellRight']),
            Paragraph(f"{ligne.prix_unitaire} Ar", styles['PharmaTableCellRight']),
            Paragraph(f"<font color='#dc2626'><b>{ligne.sous_total} Ar</b></font>", styles['PharmaTableCellRight']),
        ])

    table_data.append([
        Paragraph("<b>TOTAL REMBOURSÉ AU CLIENT</b>", styles['PharmaTableHeader']),
        Paragraph("", styles['PharmaTableHeader']),
        Paragraph("", styles['PharmaTableHeader']),
        Paragraph(f"<b>{retour.total_articles_retournes}</b>", styles['PharmaTableHeaderRight']),
        Paragraph("", styles['PharmaTableHeaderRight']),
        Paragraph(f"<b>{retour.montant_total_rembourse} Ar</b>", styles['PharmaTableHeaderRight']),
    ])

    t_articles = Table(table_data, colWidths=[6 * cm, 2.8 * cm, 2.2 * cm, 2 * cm, 2.2 * cm, 2.3 * cm])
    t_articles.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), DANGER),
        ('GRID', (0, 0), (-1, -2), 0.5, BORDER_GRAY),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, LIGHT_GRAY]),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#fee2e2")),
        ('GRID', (0, -1), (-1, -1), 0.5, colors.HexColor("#fca5a5")),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    elements.append(t_articles)
    elements.append(Spacer(1, 25))

    # Cadre signatures
    sign_data = [
        [
            Paragraph("<b>Le Client / Bénéficiaire</b><br/><font size='7' color='#64748b'>(Bon pour accord et perception)</font>", styles['PharmaTableCell']),
            Paragraph("<b>Le Pharmacien / Caissier</b><br/><font size='7' color='#64748b'>(Signature et cachet officiel)</font>", styles['PharmaTableCell'])
        ],
        ["\n\n\n", "\n\n\n"]
    ]
    t_sign = Table(sign_data, colWidths=[9 * cm, 8.5 * cm])
    t_sign.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
        ('LINEBEFORE', (1, 0), (1, -1), 0.5, BORDER_GRAY),
        ('BACKGROUND', (0, 0), (-1, 0), LIGHT_GRAY),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(t_sign)

    doc.build(elements, canvasmaker=NumberedCanvas)
    buffer.seek(0)
    return buffer.getvalue()

