#imports
import hashlib
import sqlite3
import json
import sys
import random
from datetime import datetime

#constants
DB_FILE = "choice_inc_database.db"

SEPARATOR = "=" * 60
CHOICE_SEPARATOR = "-" * 60

#Skills
SKILL_HACKING    = "Hacking"
SKILL_PERSUASION = "Persuasion"
SKILL_STEALTH    = "Stealth"

MAX_SKILL_LEVEL  = 3   
HIDDEN_TOKEN_REQ = 2   

#Player class

class Player:
    #this class stores all the players stats
        # skills, tokens, crew, scenarios visited and endings unlocked


    def __init__(self, name="Alex Chen"):
        self.name = name
        self.skills = {
            SKILL_HACKING: 0,
            SKILL_PERSUASION: 0,
            SKILL_STEALTH: 0
            }
        self.tokens = 0
        self.scenarios_visited = []
        self.endings_unlocked = []
        self.crew_member = None
        self.from_rigged_c = False
        #^this is set to true if the player chooses the rigged c path
        # it is used to trigger the secret crossover ending

    def visit_scenario(self, scenario_id):
        if scenario_id not in self.scenarios_visited:
            self.scenarios_visited.append(scenario_id)
    
    def unlock_ending(self, ending_id):
        if ending_id not in self.endings_unlocked:
            self.endings_unlocked.append(ending_id)

    def add_skill(self, skill, points=1):
        if skill in self.skills:
            self.skills[skill] = min(self.skills[skill] + points, MAX_SKILL_LEVEL)
            #^increases the skill while being capped at the max level
            print(f"Your {skill} skill has increased to level {self.skills[skill]}!")
    
    def has_skill(self, skill, level):
        return self.skills.get(skill, 0) >= level
    
    def add_tokens(self, amount):
        self.tokens += amount
        print(f"  +{amount} Token (total {self.tokens})")

    def can_access_hidden(self):
        return self.tokens >= HIDDEN_TOKEN_REQ
        #^returns true if the player has enough tokens
            #used to unlock the secret hidden scenario

    def display_stats(self):    
        print(SEPARATOR)
        print(f"  PLAYER STATS — {self.name}")
        print(SEPARATOR)
        print(f"  Skills:     Hacking {self.skills[SKILL_HACKING]}  |  Persuasion {self.skills[SKILL_PERSUASION]}  |  Stealth {self.skills[SKILL_STEALTH]}")
        print(f"  Tokens:     {self.tokens}")
        print(f"  Crew:       {self.crew_member or 'None'}")
        print(f"  Scenarios visited: {len(self.scenarios_visited)}")
        print(SEPARATOR)

#serilisation methods for the Player class into a dictionary
    def to_dict(self):
        return{
            "name":              self.name,
            "skills":            self.skills,
            "tokens":            self.tokens,
            "scenarios_visited": self.scenarios_visited,
            "endings_unlocked":  self.endings_unlocked,
            "crew_member":       self.crew_member,
            "from_rigged_c":     self.from_rigged_c,
        }        

    @classmethod
    def from_dict(cls, data):
        player =                     cls(data.get("name", "Alex Chen"))
        player.skills =              data.get("skills", player.skills)
        player.tokens =              data.get("tokens", 0)
        player.scenarios_visited =   data.get("scenarios_visited", [])
        player.endings_unlocked =    data.get("endings_unlocked", [])
        player.crew_member =         data.get("crew_member")
        player.from_rigged_c =       data.get("from_rigged_c", False)
        return player
    #returns a Player object from dictionary - the opposite of to_dict()



#SavedPlayer class
class SavedPlayer(Player):
    #inherits from the Player class
        #adds PIN hashing for the login system
        #used when loading a saved game from the database

    def __init__(self, name="Alex Chen"):
        super().__init__(name)
        self.pin_hash = ""

    def set_pin(self, pin):
        self.pin_hash = hash_password(pin)

    def check_pin(self, pin):
        return verify_password(pin, self.pin_hash)
        #^Checks if the provided pin matches the stored hash
    
    def to_dict(self):
        data = super().to_dict()
        data["pin_hash"] = self.pin_hash
        return data
    
    @classmethod
    def from_dict(cls, data):
        player =                     cls(data.get("name", "Alex Chen"))
        player.skills =              data.get("skills", player.skills)
        player.tokens =              data.get("tokens", 0)
        player.scenarios_visited =   data.get("scenarios_visited", [])
        player.endings_unlocked =    data.get("endings_unlocked", [])
        player.crew_member =         data.get("crew_member")
        player.from_rigged_c =       data.get("from_rigged_c", False)
        player.pin_hash =            data.get("pin_hash", "")
        return player 


#ScenarioStack class
class ScenarioStack:
    #A stack that tracks which scenarios have been visited
        #used for session history

    def __init__(self):
        self._stack = []

    def push(self, scenario_id):
        self._stack.append(scenario_id)

    def pop(self):
        if self.is_empty():
            return None
        return self._stack.pop()
    
    def peek(self):
        if self.is_empty():
            return None
        return self._stack[-1]
    
    def is_empty(self):
        return len(self._stack) == 0
    
    def __len__(self):
        return len(self._stack)

#Hashing and verifying passwords
def hash_password(pin):
    encoded = pin.encode("utf-8")
    digest  = hashlib.sha256(encoded).hexdigest()
    return digest
    #^hashes a PIN using SHA-256
        #plaintext is never stored in the database


def verify_password(pin, stored_hash):
    return hash_password(pin) == stored_hash

#Database

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username  TEXT PRIMARY KEY,
            pin_hash  TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saves (
            username   TEXT PRIMARY KEY,
            save_data  TEXT NOT NULL,
            saved_at   TEXT NOT NULL,
            FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()

def register_user(username, pin):
    #Registers a new user
        #returns True if successful, False if username already exists
            #IntergrityError on PRIMARY KEY
    pin_hash = hash_password(pin)
    conn     = sqlite3.connect(DB_FILE)
    cursor   = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username, pin_hash) VALUES (?, ?)", (username, pin_hash))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def login_user(username, pin):
    conn   = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT pin_hash FROM users WHERE username = ?", (username,))
    row    = cursor.fetchone()
    conn.close()
    if row is None:
        return False
    return verify_password(pin, row[0])

def save_game_db(username, player):
    conn      = sqlite3.connect(DB_FILE)
    cursor    = conn.cursor()
    save_data = json.dumps(player.to_dict())
    saved_at  = datetime.now().isoformat(timespec="seconds")
    cursor.execute("""
        INSERT OR REPLACE INTO saves (username, save_data, saved_at)
        VALUES (?, ?, ?)
    """, (username, save_data, saved_at))
    conn.commit()
    conn.close()

def load_game_db(username):
    conn   = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT save_data FROM saves WHERE username = ?", (username,))
    row    = cursor.fetchone()
    conn.close()
    if row is None:
        return None
    data = json.loads(row[0])
    return SavedPlayer.from_dict(data)

#Algorithms

def merge(left, right):
    #Merges two sorted lists into one sorted list
        #called by merge_sort()
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result

def merge_sort(lst):
    #recursively splits the list in half and merges the halves back together in sorted order
    if len(lst) <= 1:
        return lst
    mid = len(lst) // 2
    left = merge_sort(lst[:mid])
    right = merge_sort(lst[mid:])
    return merge(left, right)

def find_all_endings(scenario_id, scenarios, visited=None):
    #depth-first search through the scenario graph
        #finds every reachable ending from a given starting scenario
    if visited is None:
        visited = set()
    if scenario_id in visited or scenario_id not in scenarios:
        return []
    visited.add(scenario_id)
    scenario = scenarios[scenario_id]

    #if the scenario is an ending, return it   
    if "ending" in scenario:
        return [scenario["ending"]]

    endings = []
    for choice in scenario.get("choices", []):
        endings += find_all_endings(choice["next"], scenarios, visited)
    for choice in scenario.get("skill_choices", []):
        endings += find_all_endings(choice["next"], scenarios, visited)
    return endings

#Scenario Data

SCENARIOS = {
    #Introduction
    "intro": {
        "text": (
            "Alex Chen stares at the hospital bill on his phone.\n"
            "  His sister Angela needs treatment. She has 30 days. Treatment costs £25,000,000.\n"
            "  An message from an unknown number pops up: a criminal group \n"
            "  will pay him £50M to steal the Prometheus AI from VaultCorp.\n"
        ),
        "choices": [
            {"text": "The Grand Heist  — assemble a crew and rob VaultCorp",
             "next": "A1"},
            {"text": "The Inside Job   — get hired at VaultCorp and steal from within the company",
             "next": "B1"},
            {"text": "The Lottery Ticket — buy a ticket and wish for the best",
             "next": "C1"},
        ],
    },

    #Path A: The Grand Heist

    "A1": {
        "text": (
            "A1 — BUILDING THE CREW\n"
            "  Alex is give contacts for two specialists. He can only afford one."
        ),
        "choices": [
            {"text": "Recruit Marcus — veteran safe-cracker with experience (+1 Stealth)",
             "next": "A2", "grants_skill": SKILL_STEALTH, "crew": "Marcus"},
            {"text": "Recruit Zara — young tech prodigy (+1 Hacking)",
             "next": "A2", "grants_skill": SKILL_HACKING, "crew": "Zara"},
        ],
    },
    
    "A2": {
        "text": (
            "A2 — THE ENTRY POINT\n"
            "  The crew needs a way into VaultCorp's building."
        ),
        "choices": [
            {"text": "Disguise as maintenance workers and walk through the front door",
             "next": "A3"},
            {"text": "Cut through roof access using stolen building plans",
             "next": "A3"},
        ],
        "skill_choices": [
            {"text": "[STEALTH 2+] Use the maintenance tunnels (+1 Token)",
             "next": "A4",  # bypasses the security guard scenario entirely
             "requires_skill": SKILL_STEALTH, "requires_level": 2,
             "grants_token": 1},
        ],
    },

    "A3": {
        "text": (
            "A3 — THE SECURITY GUARD\n"
            "  A flashlight sweeps the corridor. A young guard rounds\n"
            "  the corner, hand reaching for his radio."
        ),
        "choices": [
            {"text": "Bribe the guard with £10,000", "next": "A4"},
            {"text": "Lock the guard in a side room", "next": "A4"},
            {"text": "Abort and reroute — head back to choose a different entry point", "next": "A2"},
        ],
        "skill_choices": [
            {"text": "[PERSUASION 2+] Talk the guard down without violence (+1 Token)",
             "next": "A4",
             "requires_skill": SKILL_PERSUASION, "requires_level": 2,
             "grants_token": 1},
        ],
    },

    "A4": {
        "text": (
            "A4 — THE PROMETHEUS AI\n"
            "  The Prometheus AI is split across two encrypted drives."
        ),
        "choices": [
            {"text": "Take both drives and run — speed over safety",
             "next": "A5"},
            {"text": "Spend extra time copying only the relevant data",
             "next": "A5"},
        ],
        "skill_choices": [
            {"text": "[HACKING 2+] Copy the data remotely — leave no physical evidence (+1 Token)",
             "next": "A5",
             "requires_skill": SKILL_HACKING, "requires_level": 2,
             "grants_token": 1},
        ],
    },

    "A5": {
        "text": (
            "A5 — THE DOUBLE CROSS\n"
            "  Elaine Voss reveals that the Prometheus AI is going to be sold to a\n"
            "  hostile foreign government.\n"
            "  'It's bigger than your sister, Alex.'"
        ),
        "choices": [
            {"text": "Hand it over — Angela's life comes first",
             "next": "ending_A1"},
            {"text": "Destroy the algorithm and risk Angela's life",
             "next": "ending_A2"},
            {"text": "Secretly contact the authorities and negotiate a deal to turn in Elaine in exchange for healthcare for Angela",
             "next": "ending_A3"},
        ],
    },

    "ending_A1": {
        "text": ("Ending A1 — DARK\n"
                 "  Angela receives treatment. Alex disappears.\n"
                 "  Six months later, Prometheus is weaponised by a foreign government."),
        "ending": "A1_Dark",
    },
    "ending_A2": {
        "text": ("Ending A2 — HEROIC\n"
                 "  Alex breaks the drives.\n"
                 "  Alex is arrested for theft. Angela's fate hangs in the balance."),
        "ending": "A2_Heroic",
    },
    "ending_A3": {
        "text": ("Ending A3 — BITTERSWEET\n"
                 "  The authorities raid the building. Angela receives treatment\n"
                 "  through a witness-protection settlement. Alex starts a new life\n"
                 "  under a new name."),
        "ending": "A3_Bittersweet",
    },


# Path B: The Inside Job

    "B1": {
        "text": (
            "B1 — GETTING HIRED\n"
            "  Alex applies to VaultCorp but is underqualified."
        ),
        "choices": [
            {"text": "Forge his credentials and hope for the best", "next": "B2"},
            {"text": "Ask the criminal group to pull strings",     "next": "B2"},
        ],
    },  

    "B2": {
        "text": (
            "B2 — EARNING TRUST\n"
            "  To access Prometheus, Alex needs security clearance."
        ),
        "choices": [
            {"text": "Befriend supervisor Daniel Reeves over two weeks (+1 Persuasion)",
             "next": "B3", "grants_skill": SKILL_PERSUASION},
            {"text": "Steal Daniel's access card during a company social",
             "next": "B3"},
        ],
    },

    "B3": {
        "text": (
            "B3 — THE WHISTLEBLOWER\n"
            "  A colleague named Sophie tells Alex she has evidence VaultCorp\n"
            "  is doing something illegal with Prometheus."
        ),
        "choices": [
            {"text": "Encourage Sophie to report it — creates a distraction",
             "next": "B4"},
            {"text": "Warn Sophie to stay quiet for now",
             "next": "B4"},
            {"text": "Report Sophie to management to gain trust",
             "next": "B4"},
        ],
    },

    "B4": {
        "text": (
            "B4 — THE UPLOAD\n"
            "  The upload will take 12 minutes but Alex's shift ends in 10."
        ),
        "choices": [
            {"text": "Start the upload and stall by faking a system error on his terminal to buy time",
             "next": "B5"},
            {"text": "Take a partial copy on a physical drive",
             "next": "B5"},
            {"text": "Come back tomorrow with a better plan",
             "next": "B5"},
        ],
    },

    "B5": {
        "text": (
            "B5 — VAULTCORP KNOWS\n"
            "  Unknown number: 'We know what you took. Come to the boardroom.'"
        ),
        "choices": [
            {"text": "Run — hand the data straight to the criminal group",
             "next": "ending_B1"},
            {"text": "Go to the boardroom — it could be a trap or an ally?",
             "next": "ending_B2"},
            {"text": "Delete the stolen data remotely and play innocent",
             "next": "ending_B3"},
        ],
    },

    "ending_B1": {
        "text": ("Ending B1 — DARK\n"
                 "  Angela receives the money for treatment. Alex spends the next decade as a fugitive on the run."),
        "ending": "B1_Dark",
    },
    "ending_B2": {
        "text": ("Ending B2 — AMBIGUOUS\n"
                 "  Daniel was the criminal group's contact all along.\n"
                 "  Alex walks away with a deal — but VaultCorp owns him now."),
        "ending": "B2_Ambiguous",
    },
    "ending_B3": {
        "text": ("Ending B3 — TRAGIC\n"
                 "  Alex is cleared of suspicion. Without the money, Angela's\n"
                 "  treatment plan falls through leaving her health in danger."),
        "ending": "B3_Tragic",
    },

#Path C: The Lottery Ticket

    "C1": {
        "text": (
            "C1 — THE TICKET\n"
            "  Alex stands looking at the lottery counter. His phone buzzes with a message from an unknown number:\n"
            "  'We can guarantee a win. One favour in return. Interested? Select your response below.'"
        ),
        "choices": [
            {"text": "Buy the ticket legitimately (25 percent chance)",
             "next": "C2_lottery_roll"},
            {"text": "Reply Y to the rigged offer",
             "next": "C2_rigged"},
        ],
    },

    "C2_lottery_roll": {
        "text": ("C2 — THE RESULT (HONEST LOSS)\n"
                 "  Alex loses the lottery. 20 days remain."),
        "choices": [
            {"text": "Accept the criminal group's offer  ->  Path A",
             "next": "A1"},
            {"text": "Accept the criminal group's offer  ->  Path B",
             "next": "B1"},
            {"text": "Give up on the full £25M — negotiate a partial treatment plan with the hospital by getting into debt",
             "next": "ending_C1"},
            {"text": "[HIDDEN - WIN PATH]",
             "next": "C2_lottery_win"},
        ],
    },

    "C2_lottery_win": {
        "text": ("C2 — THE WIN\n"
             "  Alex wins £30,000. Not £25M — but enough to buy some time.\n"
             "  The hospital agrees to a partial treatment plan for Angela."),
        "choices": [
            {"text": "Accept the deal and begin the partial treatment",
             "next": "ending_C1_win"},
            {"text": "Refuse — only the full £25M will do. Join the criminals",
             "next": "A1"},
    ],
    },

    "C2_rigged": {
        "text": ("C2 — THE FAVOUR (RIGGED)\n"
                 "  Phone rings at 2am. Elaine Voss: 'Get the Prometheus AI for us.'"),
        "choices": [
            {"text": "Agree to the favour  ->  Path A (crossover unlocked)",
             "next": "A1", "set_rigged_flag": True},
            {"text": "Hang up and call the police",
             "next": "ending_C2"},
        ],
    },

    "ending_C1_win": {
        "text": ("Ending C1 — LUCKY BREAK\n"
             "  The partial treatment slows Angela's condition.\n"
             "  Alex never touched the criminal world.\n"
             "  It's not a cure — but it's hope, honestly earned."),
         "ending": "C1_LuckyBreak",
    },

    "ending_C1": {
        "text": ("Ending C1 — BITTERSWEET (UNIQUE)\n"
                 "  The hospital agrees to a partial treatment plan.\n"
                 "  It buys Angela time — but no cure."),
        "ending": "C1_Bittersweet",
    },

    "ending_C2": {
        "text": ("Ending C2 — HEROIC / TRAGIC\n"
                 "  Elaine is arrested. The winnings are forfeitted.\n"
                 "  Angela's fate is uncertain."),
        "ending": "C2_HeroicTragic",
    },

    "ending_crossover": {
        "text": ("SECRET ENDING — CROSSOVER\n"
                 "  Alex recognises Marcus from a photo on Elaine's desk.\n"
                 "  He realises that the whole thing was rigged from the start."),
        "ending": "Secret_Crossover",
    },

}

# Utility functions
def print_header(title):
    print()
    print(SEPARATOR)
    print(f"  {title}")
    print(SEPARATOR)

#Choice Validation
def get_validated_choice(num_options):
    "Prompts the user for a number in range from 1 to max"
    while True:
        raw = input("  Enter choice: ").strip()
        if not raw.isdigit():
            print("  ! Please enter a number.")
            continue
        n = int(raw)
        if n < 1 or n > num_options:
            print(f"  ! Out of range. Enter 1-{num_options}.")
            continue
        return n - 1  

#Recursive game loop

def play_scenario(player, scenario_id, username, history):    
    # check that missing scenario exists
    if scenario_id not in SCENARIOS:
        print(f"  ! Missing scenario: {scenario_id}. Returning to menu.")
        return
    
    # Crossover override — if Alex came from the rigged C path and reaches
    # any A-path ending, redirects to the secret crossover ending.
    if (player.from_rigged_c and player.can_access_hidden()
        and scenario_id == "A5"):
            scenario_id = "ending_crossover"

    #Lottery roll special case
    if scenario_id == "C2_lottery_roll":
        roll = random.randint(1, 100)
        print_header("C2 — THE LOTTERY DRAW")
        print(f"  The numbers come up. Alex rolled {roll}/100.")
        if roll >= 75: #25% chance of winning
            print("  Alex wins the lottery!")
            scenario_id = "C2_lottery_win"

    scenario = SCENARIOS[scenario_id]
    history.push(scenario_id)
    player.visit_scenario(scenario_id)

    # Print scenario narrative
    if scenario_id != "C2_lottery_win":
        print_header(f"SCENARIO  {scenario_id}")
    print(f"  {scenario['text']}")
    print()
    print(f"  Skills: Hacking {player.skills[SKILL_HACKING]}  |  Persuasion {player.skills[SKILL_PERSUASION]}  |  Stealth {player.skills[SKILL_STEALTH]}")
    print(f"  Tokens: {player.tokens}")
    print(CHOICE_SEPARATOR)

    if "ending" in scenario:
        player.unlock_ending(scenario["ending"])
        print(f"  *** Ending unlocked: {scenario['ending']} ***")
        answer = input("  Save this ending to your profile? (y/n): ").strip().lower()
        if answer == "y":
            save_game_db(username, player)
            print("  Ending saved successfully.")
        else:
            print("  Ending not saved.")
        return
    
    #builds choice list
    choices = [c for c in scenario.get("choices", [])
            if not c["text"].startswith("[HIDDEN")]
    for bonus in scenario.get("skill_choices", []):
        if player.has_skill(bonus["requires_skill"], bonus["requires_level"]):
            choices.append(bonus)

    #Displays the menu
    for i, c in enumerate(choices, start=1):
        print(f"  [{i}] {c['text']}")
    print(CHOICE_SEPARATOR)

    #Input Validation
    index = get_validated_choice(len(choices))
    choice = choices[index]

    #applies skills 
    if "grants_skill" in choice:
        player.add_skill(choice["grants_skill"], 1)
    if "grants_token" in choice:
        player.add_tokens(choice["grants_token"])
    if "crew" in choice:
        player.crew_member = choice["crew"]
    if choice.get("set_rigged_flag"):
        player.from_rigged_c = True
    ans = input(" Save progress? (y/n): ").strip().lower()
    if ans == "y":
        save_game_db(username, player)
        print("Game saved successfully.")

    #Recursive call to the next scenario. 
    play_scenario(player, choice["next"], username, history)


#Session Summary
def end_session_summary(player):
    print_header("SESSION SUMMARY")
    sorted_endings = merge_sort(player.endings_unlocked[:])  
    if sorted_endings:
        print("  Endings unlocked on this profile (alphabetical):")
        for ending in sorted_endings:
            print(f"    - {ending}")
    else:
        print("  No endings unlocked yet.")
    player.display_stats()

#Main menu and login screen
def login_screen():
    #loops until the user logs in, registers, or quits
    while True:
        print_header("CHOICE INC  — LOGIN")
        print("  [1] Login")
        print("  [2] Register a new account")
        print("  [3] Quit")
        print(CHOICE_SEPARATOR)
        choice = input("  Enter choice: ").strip()

        if choice == "1":
            username = input("  Username: ").strip()
            pin      = input("  PIN: ").strip()
            if login_user(username, pin):
                print(f"  Welcome back, {username}.")
                player = load_game_db(username)
                if player is None:
                    player = Player()
                return username, player
            print("  ! Username or PIN incorrect.")

        elif choice == "2":
            username = input("  Choose a username (1-20 chars): ").strip()
            if not (1 <= len(username) <= 20):
                print("  ! Username must be between 1 and 20 characters.")
                continue
            pin = input("  Choose a numeric PIN: ").strip()
            if not pin.isdigit() or len(pin) < 4:
                print("  ! PIN must be at least 4 digits.")
                continue
            if register_user(username, pin):
                print(f"  Account created for {username}. Please log in.")
            else:
                print("  ! That username is already taken.")

        elif choice == "3":
            print("  Goodbye.")
            sys.exit(0)

        else:
            print("  ! Invalid option.")

def verify_design_with_dfs():
    #dfs = depth-first search
    reachable = set(find_all_endings("intro", SCENARIOS))
    print(f"  [DFS] {len(reachable)} unique endings reachable from intro: "
          f"{sorted(reachable)}")
    
def main():
    init_db()
    print_header("CHOICE INC")
    verify_design_with_dfs()

    username, player = login_screen()
    history = ScenarioStack()

    play_scenario(player, "intro", username, history)
    end_session_summary(player)
    print("  Thank you for playing Choice Inc.")

if __name__ == "__main__":
    main()