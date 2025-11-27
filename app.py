import streamlit as st
import pandas as pd
from auth import Authenticator
from analyzer import GrandLivreAnalyzer
import time
import os

# Configuration de la page
st.set_page_config(
    page_title="Grand Livre - Analyse Factures",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# CSS personnalisé
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 5px;
        padding: 20px;
        margin: 10px 0;
    }
    .warning-box {
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        border-radius: 5px;
        padding: 20px;
        margin: 10px 0;
    }
    .mfa-container {
        text-align: center;
        padding: 20px;
        border: 2px dashed #1f77b4;
        border-radius: 10px;
        margin: 20px 0;
    }
</style>
""", unsafe_allow_html=True)

def main():
    authenticator = Authenticator()
    analyzer = GrandLivreAnalyzer()
    
    # Gestion de l'état d'authentification
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'current_user' not in st.session_state:
        st.session_state.current_user = None
    if 'mfa_step' not in st.session_state:
        st.session_state.mfa_step = 'login'  # login → mfa_setup → mfa_verify → app
    
    # PAGE DE LOGIN
    if not st.session_state.authenticated:
        show_login_page(authenticator)
        return
    
    # APPLICATION PRINCIPALE
    show_main_app(analyzer)

def show_login_page(authenticator):
    """Affiche la page de connexion avec MFA"""
    
    st.markdown('<div class="main-header">🔐 Grand Livre - Authentification</div>', unsafe_allow_html=True)
    
    if st.session_state.mfa_step == 'login':
        show_login_form(authenticator)
    
    elif st.session_state.mfa_step == 'mfa_setup':
        show_mfa_setup(authenticator)
    
    elif st.session_state.mfa_step == 'mfa_verify':
        show_mfa_verification(authenticator)

def show_login_form(authenticator):
    """Affiche le formulaire de connexion"""
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        with st.form("login_form"):
            st.subheader("Connexion")
            
            username = st.text_input("👤 Nom d'utilisateur")
            password = st.text_input("🔒 Mot de passe", type="password")
            
            if st.form_submit_button("Se connecter", use_container_width=True):
                if authenticator.login(username, password):
                    st.session_state.current_user = username
                    user_data = authenticator.users[username]
                    
                    if user_data['mfa_enabled'] and user_data['mfa_verified']:
                        st.session_state.mfa_step = 'mfa_verify'
                    else:
                        st.session_state.mfa_step = 'mfa_setup'
                    
                    st.rerun()
                else:
                    st.error("❌ Identifiants incorrects")

def show_mfa_setup(authenticator):
    """Affiche la configuration MFA avec QR Code"""
    
    st.markdown('<div class="mfa-container">', unsafe_allow_html=True)
    st.subheader("🔐 Configuration de l'authentification à deux facteurs")
    
    username = st.session_state.current_user
    qr_code, secret = authenticator.generate_qr_code(username)
    
    st.image(qr_code, caption="Scannez ce QR Code avec Google Authenticator", width=300)
    
    st.info(f"**Code secret manuel:** `{secret}`")
    st.warning("⚠️ Gardez ce code secret en lieu sûr !")
    
    st.markdown("""
    **Instructions:**
    1. Téléchargez **Google Authenticator** sur votre téléphone
    2. Scannez le QR Code ci-dessus
    3. Ou entrez le code secret manuellement
    4. Entrez le code à 6 chiffres généré par l'application
    """)
    
    mfa_code = st.text_input("📱 Code de vérification (6 chiffres)", placeholder="123456")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.button("Vérifier le code", use_container_width=True):
            if authenticator.verify_mfa_code(username, mfa_code):
                authenticator.enable_mfa(username)
                authenticator.complete_mfa_setup(username)
                st.success("✅ MFA configuré avec succès!")
                time.sleep(2)
                st.session_state.authenticated = True
                st.session_state.mfa_step = 'app'
                st.rerun()
            else:
                st.error("❌ Code invalide")
    
    st.markdown('</div>', unsafe_allow_html=True)

def show_mfa_verification(authenticator):
    """Affiche la vérification MFA"""
    
    st.markdown('<div class="mfa-container">', unsafe_allow_html=True)
    st.subheader("📱 Vérification en deux étapes")
    
    username = st.session_state.current_user
    
    st.info("Ouvrez **Google Authenticator** sur votre téléphone et entrez le code à 6 chiffres")
    
    mfa_code = st.text_input("Code de vérification", placeholder="123456")
    
    if st.button("Vérifier", use_container_width=True):
        if authenticator.verify_mfa_code(username, mfa_code):
            st.success("✅ Connexion réussie!")
            time.sleep(1)
            st.session_state.authenticated = True
            st.session_state.mfa_step = 'app'
            st.rerun()
        else:
            st.error("❌ Code invalide")
    
    st.markdown('</div>', unsafe_allow_html=True)

def show_main_app(analyzer):
    """Affiche l'application principale"""
    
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
                
                # Analyse et génération des rapports
                if st.button("🔍 Analyser les factures", type="primary"):
                    with st.spinner("Analyse en cours..."):
                        rapports, df_analyse = analyzer.generer_rapports(df)
                    
                    # Affichage des résultats
                    show_results(rapports, df_analyse)
        
        except Exception as e:
            st.error(f"❌ Erreur lors du chargement: {str(e)}")

def show_results(rapports, df_analyse):
    """Affiche les résultats de l'analyse"""
    
    st.subheader("📈 Résultats de l'analyse")
    
    # Métriques
    col1, col2, col3, col4 = st.columns(4)
    
    total_factures = len(df_analyse)
    non_payees = rapports.get('non_payees', {}).get('count', 0)
    en_retard = rapports.get('retard', {}).get('count', 0)
    
    with col1:
        st.metric("Total Factures", total_factures)
    with col2:
        st.metric("Non Payées", non_payees)
    with col3:
        st.metric("Retard Paiement", en_retard)
    with col4:
        st.metric("Avec Pénalité", non_payees + en_retard)
    
    # Téléchargement des rapports
    st.subheader("📥 Télécharger les rapports")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if 'non_payees' in rapports:
            with open(rapports['non_payees']['fichier'], "rb") as file:
                st.download_button(
                    label=f"📋 Factures non payées ({rapports['non_payees']['count']})",
                    data=file,
                    file_name="factures_non_payees.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
    
    with col2:
        if 'retard' in rapports:
            with open(rapports['retard']['fichier'], "rb") as file:
                st.download_button(
                    label=f"⏰ Retards paiement ({rapports['retard']['count']})",
                    data=file,
                    file_name="factures_retard_paiement.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
    
    # Aperçu des données
    st.subheader("👀 Aperçu des données")
    
    tab1, tab2, tab3 = st.tabs(["Toutes les factures", "Factures non payées", "Retards paiement"])
    
    with tab1:
        st.dataframe(df_analyse, use_container_width=True)
    
    with tab2:
        if 'non_payees' in rapports:
            st.dataframe(rapports['non_payees']['data'], use_container_width=True)
        else:
            st.info("Aucune facture non payée")
    
    with tab3:
        if 'retard' in rapports:
            st.dataframe(rapports['retard']['data'], use_container_width=True)
        else:
            st.info("Aucun retard de paiement")

if __name__ == "__main__":
    main()