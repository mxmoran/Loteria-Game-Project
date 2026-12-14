import random
from datetime import datetime, timezone, timedelta

from models import Card


#Core Loteria configuration.
DECK_SIZE = 54
BOARD_ROWS = 4
BOARD_COLUMNS = 4
BOARD_SIZE = BOARD_ROWS * BOARD_COLUMNS
DRAW_INTERVAL = 2.0

#Grace period (seconds) after the 54th card finishes its interval before declaring a draw.
DECK_EXHAUSTION_GRACE = 4.0

#Party Mode configuration.
MIN_PARTY_PLAYERS = 2
MAX_PARTY_PLAYERS = 4

#Blitz Matchmaking configuration.
BLITZ_MIN_PLAYERS = 2
BLITZ_MAX_PLAYERS = 4
BLITZ_WAIT_SECONDS = 5.0
BLITZ_DRAW_INTERVAL = 2.0

#All 10 valid winning patterns for a 4x4 board (horizontal, vertical, diagonal).
WINNING_PATTERNS = [
    #Horizontal lines.
    {0, 1, 2, 3},
    {4, 5, 6, 7},
    {8, 9, 10, 11},
    {12, 13, 14, 15},

    #Vertical lines.
    {0, 4, 8, 12},
    {1, 5, 9, 13},
    {2, 6, 10, 14},
    {3, 7, 11, 15},

    #Diagonal lines.
    {0, 5, 10, 15},
    {3, 6, 9, 12}
]


#Generates a randomized deck of all 54 Loteria cards.
def generate_deck():

    cards = Card.query.order_by(Card.id).all()
    card_ids = [card.id for card in cards]

    if set(card_ids) != set(range(1, DECK_SIZE + 1)):
        raise ValueError(
            "The Loteria database must contain cards 1 through 54."
        )

    random.shuffle(card_ids)
    return card_ids


#Generates a randomized board of 16 unique cards.
def generate_board(deck):

    if len(deck) != DECK_SIZE or set(deck) != set(range(1, DECK_SIZE + 1)):
        raise ValueError("Invalid Loteria deck.")

    return random.sample(deck, BOARD_SIZE)


#Ensures timestamps use UTC consistently.
def normalize_datetime(value):

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


#Calculates how many cards have been drawn.
def get_draw_count(game, now=None):

    if game.started_at is None:
        return 0

    if now is None:
        now = datetime.now(timezone.utc)

    started_at = normalize_datetime(game.started_at)
    now = normalize_datetime(now)

    #Freeze card drawing after a game ends.
    if game.ended_at is not None:
        ended_at = normalize_datetime(game.ended_at)
        now = min(now, ended_at)

    elapsed_seconds = (now - started_at).total_seconds()

    if elapsed_seconds < 0:
        return 0

    #The first card appears immediately.
    draw_count = int(elapsed_seconds / game.draw_interval) + 1

    #Prevent drawing beyond the end of the deck.
    return min(draw_count, len(game.deck))


#Returns every card ID that has already been drawn.
def get_drawn_cards(game, now=None):

    draw_count = get_draw_count(game, now)
    return game.deck[:draw_count]


#Returns the most recently drawn card ID.
def get_current_card(game, now=None):

    drawn_cards = get_drawn_cards(game, now)

    if not drawn_cards:
        return None

    return drawn_cards[-1]


#Determines whether all cards and the grace window have elapsed without a winner.
def is_deck_exhausted(game, now=None):

    if game.status != "playing" or game.started_at is None:
        return False

    if now is None:
        now = datetime.now(timezone.utc)

    started_at = normalize_datetime(game.started_at)
    now = normalize_datetime(now)

    total_window = (len(game.deck) * game.draw_interval) + DECK_EXHAUSTION_GRACE
    return (now - started_at).total_seconds() >= total_window


#Determines whether marked positions form a winning line.
def has_winning_pattern(marked_positions):

    marked_set = set(marked_positions)
    return any(
        pattern.issubset(marked_set)
        for pattern in WINNING_PATTERNS
    )


#Returns the sorted list of positions for the first matching winning line, or None.
def get_winning_pattern(marked_positions):

    marked_set = set(marked_positions)

    for pattern in WINNING_PATTERNS:
        if pattern.issubset(marked_set):
            return sorted(pattern)

    return None


#Determines whether a card has already been called during an active game.
def can_mark_card(game, card_id, now=None):

    if game.status != "playing":
        return False

    drawn_cards = get_drawn_cards(game, now)
    return card_id in drawn_cards
