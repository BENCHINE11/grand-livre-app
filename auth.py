import streamlit as st
import pyotp
import qrcode
from PIL import Image
import io
import time
import hashlib

class Authenticator:
    def __init__(self):
        self.users_file = "users.json"
        self.load_users()
    
    def load_users(self):
        """Charge les utilisateurs depuis la session Streamlit"""
        if 'users' not in st.session_state:
            # Utilisateurs par défaut (en production, utiliser une base de données)
            st.session_state.users = {
                'admin': {
                    'password': self.hash_password('admin123'),
                    'mfa_secret': pyotp.random_base32(),
                    'mfa_enabled': False,
                    'mfa_verified': False
                },
                'comptable': {
                    'password': self.hash_password('compta2024'),
                    'mfa_secret': pyotp.random_base32(),
                    'mfa_enabled': False,
                    'mfa_verified': False
                }
            }
    
    def hash_password(self, password):
        """Hash le mot de passe"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def verify_password(self, password, hashed):
        """Vérifie le mot de passe"""
        return self.hash_password(password) == hashed
    
    def generate_qr_code(self, username):
        """Génère un QR Code pour l'authentification MFA"""
        user = st.session_state.users[username]
        totp = pyotp.TOTP(user['mfa_secret'])
        
        # Créer l'URI pour le QR Code
        provisioning_uri = totp.provisioning_uri(
            name=username,
            issuer_name="Grand Livre App"
        )
        
        # Générer le QR Code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(provisioning_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convertir en bytes pour Streamlit
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        
        return img_bytes, user['mfa_secret']
    
    def verify_mfa_code(self, username, code):
        """Vérifie le code MFA"""
        user = st.session_state.users[username]
        totp = pyotp.TOTP(user['mfa_secret'])
        return totp.verify(code)
    
    def login(self, username, password):
        """Authentification de l'utilisateur"""
        if username in st.session_state.users:
            user = st.session_state.users[username]
            if self.verify_password(password, user['password']):
                return True
        return False
    
    def enable_mfa(self, username):
        """Active le MFA pour un utilisateur"""
        st.session_state.users[username]['mfa_enabled'] = True
    
    def complete_mfa_setup(self, username):
        """Finalise la configuration MFA"""
        st.session_state.users[username]['mfa_verified'] = True