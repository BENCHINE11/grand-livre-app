import streamlit as st
import pandas as pd
import pyotp
import qrcode
from PIL import Image
import io
import time
import hashlib
import os
from datetime import datetime

# ==================== ANALYZER ====================
class GrandLivreAnalyzer:
    def __init__(self):
        self.today = datetime.now()
    
    def analyser_factures(self, df):
        # Conversion des dates
        df['Date_Facture'] = pd.to_datetime(df['Date_Facture'], errors='coerce')
        df['Date_Echeance'] = pd.to_datetime(df['Date_Echeance'], errors='coerce')
        df['Date_Paiement'] = pd.to_datetime(df['Date_Paiement'], errors='coerce')
        
        # Calcul du statut
        df['Statut'] = df.apply(self._determiner_statut, axis=1)
        df['Jours_Retard'] = df.apply(self._calculer_retard, axis=1)
        
        return df
    
    def _determiner_statut(self, row):
        if pd.isna(row['Date_Paiement']):
            return 'Non Payée'
        elif row['Date_Paiement'] > row['Date_Echeance']:
            return 'Payée après échéance'
        else:
            return 'Payée à temps'
    
    def _calculer_retard(self, row):
        if row['Statut'] == 'Non Payée':
            return max(0, (self.today - row['Date_Echeance']).days)
        elif row['Statut'] == 'Payée après échéance':
            return (row['Date_Paiement'] - row['Date_Echeance']).days
        else:
            return 0
    
    def generer_rapports(self, df):
        df_analyse = self.analyser_factures(df)
        
        # Création du dossier rapports
        if not os.path.exists('rapports'):
            os.makedirs('rapports')
        
        rapports = {}
        
        # TABLEAU 1 : Factures non payées
        non_payees = df_analyse[df_analyse['Statut'] == 'Non Payée'].copy()
        if not non_payees.empty:
            non_payees = non_payees.sort_values(['Fournisseur', 'Jours_Retard'], ascending=[True, False])
            non_payees['Jours_Retard'] = non_payees['Jours_Retard'].astype(int)
            
            fichier_non_payees = 'rapports/factures_non_payees.xlsx'
            self._creer_excel(non_payees, fichier_non_payees, 'Factures Non Payées')
            rapports['non_payees'] = {
                'fichier': fichier_non_payees,
                'count': len(non_payees),
                'data': non_payees
            }
        
        # TABLEAU 2 : Factures en retard
        retard = df_analyse[df_analyse['Statut'] == 'Payée après échéance'].copy()
        if not retard.empty:
            retard = retard.sort_values(['Fournisseur', 'Jours_Retard'], ascending=[True, False])
            retard['Jours_Retard'] = retard['Jours_Retard'].astype(int)
            
            fichier_retard = 'rapports/factures_retard_paiement.xlsx'
            self._creer_excel(retard, fichier_retard, 'Retards Paiement')
            rapports['retard'] = {
                'fichier': fichier_retard,
                'count': len(retard),
                'data': retard
            }
        
        return rapports, df_analyse
    
    def _creer_excel(self, df, fichier_sortie, nom_feuille):
        """Crée un fichier Excel"""
        colonnes_export = [
            'Fournisseur', 'Numero_Facture', 'Date_Facture', 
            'Date_Echeance', 'Devise', 'Jours_Retard'
        ]
        
        if 'Date_Paiement' in df.columns:
            colonnes_export.insert(4, 'Date_Paiement')
        
        df_export = df[colonnes_export].copy()
        
        # Formater les dates
        for col in ['Date_Facture', 'Date_Echeance', 'Date_Paiement']:
            if col in df_export.columns:
                df_export[col] = df_export[col].dt.strftime('%d/%m/%Y')
        
        with pd.ExcelWriter(fichier_sortie, engine='openpyxl') as writer:
            df_export.to_excel(writer, sheet_name=nom_feuille, index=False)
            
            workbook = writer.book
            worksheet = writer.sheets[nom_feuille]
            
            # Ajuster la largeur des colonnes
            column_widths = {'A': 30, 'B': 20, 'C': 15, 'D': 15, 'E': 10, 'F': 15}
            if 'Date_Paiement' in df_export.columns:
                column_widths['E'] = 15
                column_widths['F'] = 10
                column_widths['G'] = 15
            
            for col, width in column_widths.items():
                worksheet.column_dimensions[col].width = width

# ==================== AUTHENTIFICATION ====================
class Authenticator:
    def __init__(self):
        if 'users' not in st.session_state:
            st.session_state.users = {
                'admin': {
                    'password': self.hash_password('admin123'),
                    'mfa_secret': pyotp.random_base32(),
                    'mfa_enabled': False
                },
                'comptable': {
                    'password': self.hash_password('compta2024'),
                    'mfa_secret': pyotp.random_base32(),
                    'mfa_enabled': False
                }
            }
    
    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password, hashed):
        return self.hash_password(password) == hashed
    
    def generate_qr_code(self, username):
        user = st.session_state.users[username]
        totp = pyotp.TOTP(user['mfa_secret'])
        provisioning_uri = totp.provisioning_uri(name=username, issuer_name="Grand Livre App")
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(provisioning_uri)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        return img_bytes
    
    def verify_mfa_code(self, username, code):
        user = st.session_state.users[username]
        totp = pyotp.TOTP(user['mfa_secret'])
        return totp.verify(code)
    
    def login(self, username, password):
        if username in st.session_state.users:
            user = st.session_state.users[username]
            return self.verify_password(password, user['password'])
        return False

# ==================== APPLICATION ====================
st.set_page_config(page_title="Grand Livre", page_icon="📊", layout="wide")

st.markdown("""
<style>
    .main-header { 
        font-size: 2.5rem; 
        color: #1f77b4; 
        text-align: center; 
        margin-bottom: 2rem; 
    }
    .mfa-container { 
        text-align: center; 
        padding: 20px; 
        border: 2px dashed #1f77b4; 
        border-radius: 10px; 
        margin: 20px 0; 
    }
    .result-section { 
        background-color: #f8f9fa; 
        padding: 20px; 
        border-radius: 10px; 
        margin: 10px 0; 
        border-left: 5px solid #1f77b4;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 15px;
        border-radius: 10px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

def main():
    authenticator = Authenticator()
    analyzer = GrandLivreAnalyzer()
    
    # Initialisation de l'état de session
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'current_user' not in st.session_state:
        st.session_state.current_user = None
    if 'mfa_step' not in st.session_state:
        st.session_state.mfa_step = 'login'
    if 'analysis_results' not in st.session_state:
        st.session_state.analysis_results = None
    if 'uploaded_file' not in st.session_state:
        st.session_state.uploaded_file = None
    
    if not st.session_state.authenticated:
        show_login_page(authenticator)
        return
    
    show_main_app(analyzer)

def show_login_page(authenticator):
    st.markdown('<div class="main-header">🔐 Grand Livre - Authentification</div>', unsafe_allow_html=True)
    
    if st.session_state.mfa_step == 'login':
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            with st.form("login_form"):
                st.subheader("Connexion")
                username = st.text_input("👤 Nom d'utilisateur")
                password = st.text_input("🔒 Mot de passe", type="password")
                if st.form_submit_button("Se connecter", use_container_width=True):
                    if authenticator.login(username, password):
                        st.session_state.current_user = username
                        st.session_state.mfa_step = 'mfa_setup'
                        st.rerun()
                    else:
                        st.error("❌ Identifiants incorrects")
    
    elif st.session_state.mfa_step == 'mfa_setup':
        st.markdown('<div class="mfa-container">', unsafe_allow_html=True)
        st.subheader("🔐 Configuration MFA")
        username = st.session_state.current_user
        qr_code = authenticator.generate_qr_code(username)
        st.image(qr_code, caption="Scannez avec Google Authenticator", width=300)
        mfa_code = st.text_input("📱 Code de vérification (6 chiffres)", placeholder="123456")
        if st.button("Vérifier le code", use_container_width=True):
            if authenticator.verify_mfa_code(username, mfa_code):
                st.success("✅ MFA configuré avec succès!")
                time.sleep(2)
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("❌ Code invalide")
        st.markdown('</div>', unsafe_allow_html=True)

def show_main_app(analyzer):
    # Header
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.markdown('<div class="main-header">📊 Analyse du Grand Livre</div>', unsafe_allow_html=True)
    with col3:
        if st.button("🚪 Déconnexion"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()
    
    # Upload du fichier
    st.subheader("📁 Import du Grand Livre")
    
    uploaded_file = st.file_uploader(
        "Choisissez votre fichier Grand Livre", 
        type=['xlsx', 'xls', 'csv'],
        help="Le fichier doit contenir les colonnes: Fournisseur, Numero_Facture, Date_Facture, Date_Echeance, Devise, Date_Paiement"
    )
    
    if uploaded_file is not None:
        try:
            # Lecture du fichier
            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
            
            # Validation des colonnes
            required_columns = ['Fournisseur', 'Numero_Facture', 'Date_Facture', 
                              'Date_Echeance', 'Devise', 'Date_Paiement']
            
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                st.error(f"❌ Colonnes manquantes: {', '.join(missing_columns)}")
            else:
                st.success(f"✅ Fichier chargé: {len(df)} factures")
                
                # Bouton d'analyse
                if st.button("🔍 Analyser les factures", type="primary", use_container_width=True):
                    with st.spinner("🔍 Analyse en cours..."):
                        rapports, df_analyse = analyzer.generer_rapports(df)
                        st.session_state.analysis_results = {
                            'rapports': rapports,
                            'df_analyse': df_analyse
                        }
                    st.success("✅ Analyse terminée!")
                    st.rerun()
        
        except Exception as e:
            st.error(f"❌ Erreur lors du chargement: {str(e)}")
    
    # Affichage des résultats si disponibles
    if st.session_state.analysis_results:
        show_analysis_results(st.session_state.analysis_results)

def show_analysis_results(results):
    """Affiche les résultats de l'analyse sous forme de tables"""
    
    rapports = results['rapports']
    df_analyse = results['df_analyse']
    
    st.markdown("---")
    st.subheader("📊 Résultats de l'analyse")
    
    # Métriques en haut
    col1, col2, col3, col4 = st.columns(4)
    
    total_factures = len(df_analyse)
    non_payees = rapports.get('non_payees', {}).get('count', 0)
    en_retard = rapports.get('retard', {}).get('count', 0)
    avec_penalite = non_payees + en_retard
    
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <h3>📈 Total</h3>
            <h2>{total_factures}</h2>
            <p>Factures analysées</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <h3>🔴 Non Payées</h3>
            <h2>{non_payees}</h2>
            <p>Factures impayées</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <h3>🟠 En Retard</h3>
            <h2>{en_retard}</h2>
            <p>Paiements tardifs</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <h3>💰 Pénalités</h3>
            <h2>{avec_penalite}</h2>
            <p>Total avec pénalité</p>
        </div>
        """, unsafe_allow_html=True)
    
    # Tables détaillées avec onglets
    st.markdown("---")
    st.subheader("📋 Détail des factures")
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Vue d'ensemble", 
        "🔴 Factures non payées", 
        "🟠 Retards paiement", 
        "✅ Factures à jour"
    ])
    
    with tab1:
        st.markdown("### Toutes les factures")
        st.dataframe(
            df_analyse[[
                'Fournisseur', 'Numero_Facture', 'Date_Facture', 
                'Date_Echeance', 'Devise', 'Statut', 'Jours_Retard'
            ]],
            use_container_width=True,
            height=400
        )
    
    with tab2:
        if 'non_payees' in rapports:
            st.markdown("### 🔴 Factures non payées")
            st.info(f"**{rapports['non_payees']['count']} factures non payées trouvées**")
            
            df_non_payees = rapports['non_payees']['data']
            st.dataframe(
                df_non_payees[[
                    'Fournisseur', 'Numero_Facture', 'Date_Facture', 
                    'Date_Echeance', 'Devise', 'Jours_Retard'
                ]],
                use_container_width=True,
                height=400
            )
            
            # Statistiques par fournisseur
            st.markdown("#### 📈 Répartition par fournisseur")
            stats_fournisseurs = df_non_payees.groupby('Fournisseur').agg({
                'Numero_Facture': 'count',
                'Jours_Retard': 'mean'
            }).round(1).reset_index()
            stats_fournisseurs.columns = ['Fournisseur', 'Nombre de factures', 'Retard moyen (jours)']
            st.dataframe(stats_fournisseurs, use_container_width=True)
        else:
            st.success("🎉 Aucune facture non payée trouvée !")
    
    with tab3:
        if 'retard' in rapports:
            st.markdown("### 🟠 Factures payées après échéance")
            st.warning(f"**{rapports['retard']['count']} factures payées en retard**")
            
            df_retard = rapports['retard']['data']
            st.dataframe(
                df_retard[[
                    'Fournisseur', 'Numero_Facture', 'Date_Facture', 
                    'Date_Echeance', 'Date_Paiement', 'Devise', 'Jours_Retard'
                ]],
                use_container_width=True,
                height=400
            )
            
            # Top des retards
            st.markdown("#### ⏰ Plus gros retards")
            top_retards = df_retard.nlargest(10, 'Jours_Retard')[['Fournisseur', 'Numero_Facture', 'Jours_Retard']]
            st.dataframe(top_retards, use_container_width=True)
        else:
            st.success("🎉 Aucun retard de paiement trouvé !")
    
    with tab4:
        factures_a_jour = df_analyse[df_analyse['Statut'] == 'Payée à temps']
        if not factures_a_jour.empty:
            st.markdown("### ✅ Factures payées à temps")
            st.success(f"**{len(factures_a_jour)} factures réglées dans les délais**")
            st.dataframe(
                factures_a_jour[[
                    'Fournisseur', 'Numero_Facture', 'Date_Facture', 
                    'Date_Echeance', 'Date_Paiement', 'Devise'
                ]],
                use_container_width=True,
                height=400
            )
        else:
            st.info("ℹ️ Aucune facture payée à temps trouvée")
    
    # Section de téléchargement
    st.markdown("---")
    st.subheader("📥 Télécharger les rapports")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if 'non_payees' in rapports:
            with open(rapports['non_payees']['fichier'], "rb") as file:
                st.download_button(
                    label=f"📋 Factures non payées ({rapports['non_payees']['count']})",
                    data=file,
                    file_name="factures_non_payees.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
    
    with col2:
        if 'retard' in rapports:
            with open(rapports['retard']['fichier'], "rb") as file:
                st.download_button(
                    label=f"⏰ Retards paiement ({rapports['retard']['count']})",
                    data=file,
                    file_name="factures_retard_paiement.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
    
    with col3:
        # Rapport complet
        fichier_complet = 'rapports/rapport_complet.xlsx'
        with pd.ExcelWriter(fichier_complet, engine='openpyxl') as writer:
            df_analyse.to_excel(writer, sheet_name='Toutes les factures', index=False)
            if 'non_payees' in rapports:
                rapports['non_payees']['data'].to_excel(writer, sheet_name='Non Payées', index=False)
            if 'retard' in rapports:
                rapports['retard']['data'].to_excel(writer, sheet_name='Retards', index=False)
        
        with open(fichier_complet, "rb") as file:
            st.download_button(
                label="📊 Rapport complet",
                data=file,
                file_name="rapport_complet.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
    
    # Bouton de validation
    st.markdown("---")
    st.subheader("✅ Validation des résultats")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        if st.button("✔️ Valider l'analyse et générer les rapports", type="primary", use_container_width=True):
            st.balloons()
            st.success("""
            ✅ Analyse validée avec succès !
            
            **Prochaines étapes :**
            - Les rapports Excel ont été générés
            - Vous pouvez les télécharger ci-dessus
            - Partagez-les avec le service comptable
            - Planifiez les relances clients
            """)

if __name__ == "__main__":
    main()