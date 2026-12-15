from app import app
from extensions import db
from models import Card

# Traditional Loteria cards in numerical order.
CARD_NAMES = [
    "El Gallo",
    "El Diablito",
    "La Dama",
    "El Catrín",
    "El Paraguas",  
    "La Sirena",
    "La Escalera",
    "La Botella",
    "El Barril",
    "El Árbol",
   "El Melón",
   "El Valiente",
   "El Gorrito",
   "La Muerte",
   "La Pera",
   "La Bandera",
   "El Bandolón",
   "El Violoncello",
  "La Garza",
  "El Pájaro",
  "La Mano",
  "La Bota",
  "La Luna",
  "El Cotorro",
  "El Borracho",
  "El Bailarin",
  "El Corazón",
  "La Sandía",
  "El Tambor",
  "El Camarón",
    "Las Jaras",
    "El Músico",
    "La Araña",
   "El Soldado",
    "La Estrella",
    "El Cazo",
    "El Mundo",
    "El Apache",
    "El Nopal",
    "El Alacrán",
   "La Rosa",
   "La Calavera",
   "La Campana",
   "El Cantarito",
   "El Venado",
   "El Sol",
   "La Corona",
   "La Chalupa",
   "El Pino",
   "El Pescado",
   "La Palma",
   "La Maceta",
   "El Arpa",
   "La Rana"
]


def seed_cards():

    added = 0

    # Assign each card its traditional number.
    for card_id, name in enumerate(CARD_NAMES, start=1):

        # Check whether the card already exists.
        existing_card = db.session.get(Card, card_id)

        if existing_card is None:

            card = Card(
                id=card_id,
                name=name,
                image_path=f"images/cards/{card_id:02d}.png"
            )

            db.session.add(card)
            added += 1
            
    # Update the renamed card without changing its ID.
    renamed_card = db.session.get(Card, 26)

    if renamed_card is not None:
        renamed_card.name = "El Bailarín"

    db.session.commit()

    print(f"{added} new cards added.")
    print(f"Total cards: {Card.query.count()}")


if __name__ == "__main__":

    with app.app_context():
        db.create_all()
        seed_cards()
