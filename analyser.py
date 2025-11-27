import pandas as pd
from datetime import datetime
import os

class GrandLivreAnalyzer:
    def __init__(self):
        self.today = datetime.now()
    
    def analyser_factures(self, df):
        """Analyse et classe les factures"""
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
        """Génère les rapports Excel"""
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