"""
Set up FNET's real structure: teams, staff, products. Safe to run again.

    python manage.py setup_fnet --password <initial password>
    python manage.py import_tracker "S&L Daily Tracker ... .xlsx"
"""
import os
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.banking.models import Product
from apps.staff.models import Team, User

TEAMS = {
    "earth19": ("Team Earth", "Lashibi Com. 19 Junction + Water Works"),
    "pink": ("Team Pink", "Round About + Comm. 18, 19 & 20 + Spintex"),
    "air_north": ("Team Air", "North Lashibi + African Angels"),
    "water_west": ("Team Water", "West Lashibi + Farm Vivian + Rising Star School"),
    "fire_klagon_b": ("Team Fire", "Klagon Ayigekope + Zone B"),
    "earth_ht": ("Team Earth", "High Tension B + Celebrity Hill Zone B + Lagoon View"),
    "earth_east": ("Team Earth", "East Lashibi + Aseda Supermarket + The Next Food"),
    "earth_atinga": ("Team Earth", "Atinga + Old Lashibi School"),
    "water_central": ("Team Water", "Central Lashibi + Shallom Motors"),
    "fire_ht_a": ("Team Fire", "High Tension A + Emef Estate Road + Celebrity Hill Zone A"),
    "fire_cac": ("Team Fire", "CAC + Shell/Goil + Everton Park + Emef Taxi Junction"),
    "fire_klagon_a": ("Team Fire", "Signboard Down + Klagon Zone A"),
    "air_ashaiman": ("Team Air Ashaiman", "Kuffour Station + Main Station + Fuel Station + Franko Phones"),
    "air_estate": ("Team Air", "Estate Junction Zone A & B + Spintex"),
    "air_spintex": ("Team Air", "Spintex / Crisberry"),
    "green": ("Team Green", "Morning rounds collection + Students"),
    "black": ("Team Black", "Strategy & tactical"),
    "white": ("Team White", "Main office"),
}

# username, first, last, rank, team key, tracker name, title
OFFICERS = [
    ("diana", "Diana", "Sebi-Mawelerdeye", "OTHER", "earth19", "DIANA", "Operations Officer"),
    ("betty", "Betty", "Bentum", "SNR", "pink", "BETTY", ""),
    ("martha", "Martha", "Adutey", "JNR", "air_north", "MARTHA", ""),
    ("gloria", "Gloria", "Bortey", "EXEC", "water_west", "GLORIA", ""),
    ("priscilla", "Priscilla", "Akuinor", "EXEC", "fire_klagon_b", "EMMA TK+EDITH", ""),
    ("korkor", "Vivian", "Korkor", "EXEC", "earth_ht", "KORKOR", ""),
    ("esther.t", "Esther", "Tawiah", "JNR", "earth_east", "JNR. ESTHER", ""),
    ("saraphina", "Saraphina", "Agyemang", "JNR", "earth_atinga", "SERAPHINE", ""),
    ("felicia", "Felicia", "Borkor Akwetey", "SNR", "water_central", "FELICIA", ""),
    ("freda", "Freda Elorm", "Dzimabi", "JNR", "fire_ht_a", "FREDA", ""),
    ("benedicta", "Benedicta", "Dzenyo Mawuena", "EXEC", "fire_cac", "BENEDICTA", ""),
    ("roseline", "Roseline", "", "JNR", "fire_klagon_a", "ROSE+JOE", ""),
    ("esther.f", "Esther", "Fansey", "EXEC", "air_ashaiman", "SNR. ESTHER", ""),
    ("faustina.c", "Faustina", "Cudjoe", "SNR", "air_estate", "FAUSTINA", ""),
    ("faustina.s", "Faustina", "", "SNR", "air_spintex", "SPINTEX/CRISBERRY", "Field Banker (Spintex / Crisberry)"),
]
RANK_RATE = {"JNR": Decimal("1.30"), "SNR": Decimal("1.50"), "EXEC": Decimal("2.00"), "OTHER": Decimal("1.50")}

PRODUCTS = [
    ("SUSU", "Susu", "SUSU"), ("OBOAFO", "Oboafo Savings", "SAVINGS"), ("ODENEHO", "Odeneho Savings", "SAVINGS"),
    ("FAPEM", "Fapem Savings", "SAVINGS"), ("MAYEYE", "Mayeye Savings", "SAVINGS"),
    ("ABOFRAPA", "Abofrapa Savings", "SAVINGS"), ("PANINSINI", "Paninsini Savings", "SAVINGS"),
]


class Command(BaseCommand):
    help = "Create FNET's teams, staff logins and products (existing records are left alone)."

    def add_arguments(self, parser):
        parser.add_argument("--password", default=os.environ.get("FNET_INITIAL_PASSWORD", ""),
                            help="Initial password for new staff logins (or set FNET_INITIAL_PASSWORD)")

    def handle(self, *args, password, **opts):
        if len(password) < 10:
            raise CommandError("Give an initial password of at least 10 characters with --password.")
        created = []
        with transaction.atomic():
            teams = {k: Team.objects.get_or_create(name=n, areas=a)[0] for k, (n, a) in TEAMS.items()}

            def make(username, first, last, role, **extra):
                user, made = User.objects.get_or_create(username=username, defaults={
                    "first_name": first, "last_name": last, "role": role, **extra})
                if made:
                    user.set_password(password)
                    user.save()
                    created.append(username)

            make("ceo", "FNET", "CEO", User.Role.CEO, is_staff=True, is_superuser=True, title="Chief Executive Officer")
            make("manager", "Retail Banking", "Manager", User.Role.MANAGER, is_staff=True, title="Retail Banking Manager")
            make("cashier", "Office", "Cashier", User.Role.CASHIER, title="Operations / Cashier", team=teams["white"])
            make("bright", "Bright", "Odum", User.Role.LOAN_OFFICER, title="Loan Officer + Administration",
                 team=teams["black"], tracker_name="MR. BRIGHT")
            for username, first, last, rank, team, tracker, title in OFFICERS:
                make(username, first, last, User.Role.OFFICER, rank=rank, team=teams[team], tracker_name=tracker,
                     title=title or dict(User.Rank.choices)[rank], commission_rate=RANK_RATE[rank])
            for code, name, kind in PRODUCTS:
                Product.objects.get_or_create(code=code, defaults={"name": name, "kind": kind})
        self.stdout.write(self.style.SUCCESS(
            f"FNET ready. New logins: {', '.join(created) or 'none'}. Ask every user to change their password."))
