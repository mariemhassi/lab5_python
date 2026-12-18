
"""csv_import.py : import CSV sécurisé avec exceptions personnalisées.

Sections : 1) csv_reader  2) main  3) tests_csv
"""

import logging
import math
import os
import sys
import tempfile
import unittest

# ===========================================================================
# 1. csv_reader : exceptions + fonction charger_csv
# ===========================================================================
logger = logging.getLogger("csv_import")
logger.addHandler(logging.NullHandler())  # silencieux tant que main() ne configure rien


class CsvException(Exception):
    """Exception de base pour toutes les erreurs d'import CSV."""

    def __init__(self, message):
        super().__init__(message)


class FichierIntrouvableException(CsvException):
    pass


class LigneInvalideException(CsvException):
    pass


class PrixNegatifException(CsvException):
    pass


def _valider_ligne(ligne, numero):
    """Valide une ligne 'id;nom;prix' et renvoie un dictionnaire."""
    colonnes = [c.strip() for c in ligne.split(";")]
    if len(colonnes) != 3:
        raise LigneInvalideException(
            f"Ligne {numero} : 3 colonnes attendues, {len(colonnes)} trouvée(s)."
        )

    id_txt, nom, prix_txt = colonnes

    if not id_txt.isdigit():
        raise LigneInvalideException(f"Ligne {numero} : identifiant invalide ({id_txt!r}).")
    if not nom:
        raise LigneInvalideException(f"Ligne {numero} : nom vide.")

    try:
        prix = float(prix_txt)
    except ValueError:
        raise LigneInvalideException(
            f"Ligne {numero} : prix non numérique ({prix_txt!r})."
        ) from None
    if not math.isfinite(prix):
        raise LigneInvalideException(f"Ligne {numero} : prix non numérique ({prix_txt!r}).")
    if prix <= 0:
        raise PrixNegatifException(
            f"Ligne {numero} : le prix doit être strictement positif ({prix})."
        )

    return {"id": int(id_txt), "nom": nom, "prix": prix}


def charger_csv(chemin):
    """Renvoie une liste de dictionnaires {"id", "nom", "prix"} ou lève une CsvException.

    Les lignes vides sont ignorées. Aucune sortie console : seules les
    exceptions signalent les erreurs.
    """
    if not os.path.isfile(chemin):
        logger.error("Fichier introuvable : %s", chemin)
        raise FichierIntrouvableException(f"Fichier introuvable : {chemin}")

    articles = []
    with open(chemin, encoding="utf-8", newline="") as fichier:
        for numero, ligne in enumerate(fichier, start=1):
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                articles.append(_valider_ligne(ligne, numero))
            except CsvException as e:
                logger.error("%s (fichier : %s)", e, chemin)
                raise
    return articles


# ===========================================================================
# 2. main : point d'entrée et affichage des messages utilisateur
# ===========================================================================
def main(chemin="articles.csv"):
    logging.basicConfig(
        filename="erreurs.log",
        level=logging.ERROR,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )
    try:
        articles = charger_csv(chemin)
    except FichierIntrouvableException as e:
        print(f"Erreur : {e}\nVérifiez le chemin du fichier.")
        return 1
    except PrixNegatifException as e:
        print(f"Erreur de prix : {e}\nCorrigez le prix dans le fichier.")
        return 2
    except LigneInvalideException as e:
        print(f"Erreur de format : {e}\nFormat attendu : id;nom;prix")
        return 3
    except CsvException as e:  # filet de sécurité de la hiérarchie
        print(f"Erreur d'import : {e}")
        return 4

    print(f"Import réussi : {len(articles)} article(s) chargé(s).")
    for a in articles:
        print(f" - [{a['id']}] {a['nom']} : {a['prix']:.2f} €")
    return 0


# ===========================================================================
# 3. tests_csv : tests unitaires
# ===========================================================================
class TestChargerCsv(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)

    def _fichier(self, contenu):
        chemin = os.path.join(self.dossier.name, "articles.csv")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(contenu)
        return chemin

    def test_csv_valide(self):
        chemin = self._fichier("1;Clavier;25.90\n2;Souris;12.50\n3;Écran;149\n")
        articles = charger_csv(chemin)
        self.assertEqual(len(articles), 3)
        self.assertEqual(articles[0], {"id": 1, "nom": "Clavier", "prix": 25.90})
        self.assertIsInstance(articles[2]["prix"], float)

    def test_lignes_vides_ignorees(self):
        chemin = self._fichier("\n1;Clavier;25.90\n\n   \n2;Souris;12.50\n\n")
        self.assertEqual(len(charger_csv(chemin)), 2)

    def test_fichier_absent(self):
        with self.assertRaises(FichierIntrouvableException):
            charger_csv(os.path.join(self.dossier.name, "inexistant.csv"))

    def test_prix_texte(self):
        chemin = self._fichier("1;Clavier;abc\n")
        with self.assertRaises(LigneInvalideException):
            charger_csv(chemin)

    def test_prix_negatif(self):
        chemin = self._fichier("1;Clavier;-5\n")
        with self.assertRaises(PrixNegatifException):
            charger_csv(chemin)

    def test_prix_zero(self):
        chemin = self._fichier("1;Clavier;0\n")
        with self.assertRaises(PrixNegatifException):
            charger_csv(chemin)

    def test_colonne_manquante(self):
        chemin = self._fichier("1;Clavier\n")
        with self.assertRaises(LigneInvalideException):
            charger_csv(chemin)

    def test_colonne_en_trop(self):
        chemin = self._fichier("1;Clavier;25.90;extra\n")
        with self.assertRaises(LigneInvalideException):
            charger_csv(chemin)

    def test_hierarchie(self):
        chemin = self._fichier("1;Clavier;abc\n")
        with self.assertRaises(CsvException):  # capture via la classe de base
            charger_csv(chemin)

    def test_numero_ligne_dans_message(self):
        chemin = self._fichier("1;Clavier;25.90\n\n2;Souris;abc\n")
        with self.assertRaises(LigneInvalideException) as ctx:
            charger_csv(chemin)
        self.assertIn("Ligne 3", str(ctx.exception))


# ===========================================================================
# Lancement
# ===========================================================================
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        unittest.main(argv=[sys.argv[0]])
    else:
        sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "articles.csv"))
        