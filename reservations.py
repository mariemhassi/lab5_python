"""reservations.py : exceptions métier, validation et journalisation."""

import logging
from collections import deque
from itertools import count

# Extension 1 : journal de toutes les tentatives (réussies ou non)
logging.basicConfig(
    filename="reservations.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


# ---------------------------------------------------------------------------
# Hiérarchie des exceptions
# ---------------------------------------------------------------------------
class ReservationException(Exception):
    def __init__(self, message):
        super().__init__(message)


class CapaciteDepasseeException(ReservationException): pass
class NombreInvalideException(ReservationException): pass
class NomClientInvalideException(ReservationException): pass


# ---------------------------------------------------------------------------
# Classe métier
# ---------------------------------------------------------------------------
class Evenement:
    def __init__(self, nom, capacite):
        self.nom = nom
        self.capacite = capacite
        self.places_reservees = 0
        self.reservations = {}        # id -> (nom_client, nb_places)
        self.file_attente = deque()   # Extension 2 : file d'attente (FIFO)
        self._compteur = count(1)     # Extension 3 : générateur d'identifiants

    # --- validation -------------------------------------------------------
    def _valider(self, nom_client, nb_places):
        if not isinstance(nom_client, str) or not nom_client.strip():
            raise NomClientInvalideException("Nom du client requis.")
        if not isinstance(nb_places, int) or nb_places <= 0:
            raise NombreInvalideException("Nombre de places invalide.")

    # --- confirmation d'une réservation ----------------------------------
    def _confirmer(self, nom_client, nb_places):
        id_reservation = f"RES-{next(self._compteur):03d}"
        self.reservations[id_reservation] = (nom_client, nb_places)
        self.places_reservees += nb_places
        print(f"Réservation confirmée pour {nom_client} ({nb_places} places) "
              f"[ID: {id_reservation}].")
        logging.info("SUCCES - %s : %s, %s places (%s)",
                     self.nom, nom_client, nb_places, id_reservation)
        return id_reservation

    # --- réservation ------------------------------------------------------
    def reserver(self, nom_client, nb_places, file_attente=False):
        try:
            self._valider(nom_client, nb_places)
            if self.places_reservees + nb_places > self.capacite:
                if file_attente:
                    self.file_attente.append((nom_client, nb_places))
                    print(f"Capacité atteinte : {nom_client} ({nb_places} places) "
                          f"placé en file d'attente.")
                    logging.warning("ATTENTE - %s : %s, %s places",
                                    self.nom, nom_client, nb_places)
                    return None
                raise CapaciteDepasseeException("Capacité dépassée.")
        except ReservationException as e:
            logging.error("ECHEC - %s : %r, %r places -> %s",
                          self.nom, nom_client, nb_places, e)
            raise
        return self._confirmer(nom_client, nb_places)

    # --- annulation + traitement de la file d'attente --------------------
    def annuler(self, id_reservation):
        if id_reservation not in self.reservations:
            logging.error("ECHEC - annulation : %s introuvable", id_reservation)
            raise ReservationException("Réservation introuvable.")
        nom_client, nb_places = self.reservations.pop(id_reservation)
        self.places_reservees -= nb_places
        print(f"Réservation {id_reservation} annulée ({nom_client}, {nb_places} places).")
        logging.info("ANNULATION - %s : %s (%s)", self.nom, id_reservation, nom_client)
        self._traiter_file_attente()

    def _traiter_file_attente(self):
        while self.file_attente:
            nom_client, nb_places = self.file_attente[0]
            if self.places_reservees + nb_places > self.capacite:
                break
            self.file_attente.popleft()
            self._confirmer(nom_client, nb_places)

    def afficher(self):
        print(f"Événement: {self.nom} — {self.places_reservees}/{self.capacite} places réservées")


# ---------------------------------------------------------------------------
# Exemple d'utilisation de l'énoncé
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    try:
        event = Evenement("Concert", 5)
        event.reserver("", 2)
    except ReservationException as e:
        print("Erreur:", e)

    # --- Démonstration des extensions ---
    print("\n--- Extensions ---")
    event = Evenement("Concert", 5)

    id_alice = event.reserver("Alice", 3)

    try:
        event.reserver("Bob", 4)
    except CapaciteDepasseeException as e:
        print("Erreur:", e)

    event.reserver("Bob", 4, file_attente=True)

    try:
        event.reserver("Clara", 0)
    except ReservationException as e:
        print("Erreur:", e)

    event.afficher()
    event.annuler(id_alice)   # libère 3 places : Bob passe de la file d'attente à confirmé
    event.afficher()