from datetime import timedelta
from getpass import getpass

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from tasks.access import ADMIN_GROUP
from tasks.models import Category, Project, Task


TASKS = [
    ("Жоба кезеңдерін келісу", "Жұмысты кезеңдерге бөліп, мерзімін нақтылау.", "done"),
    ("Пәндік саланы сипаттау", "README үшін пайдаланушы сценарийлерін жинау.", "done"),
    ("Модельдер сызбасын дайындау", "Байланыстардың түрлерін және жазба иелерін көрсету.", "done"),
    ("ER-диаграмма жасау", "Жобаның, тапсырманың және санаттың сыртқы кілттерін көрсету.", "done"),
    ("Бет құрылымын жасау", "Бет торын, мәзірді және кіру пішінін реттеу.", "done"),
    ("Маршруттарды атау", "URL атаулары бір үлгіге сай екенін тексеру.", "done"),
    ("Орнату жолын жазу", "Windows пен Docker үшін командаларды қосу.", "todo"),
    ("Жобаны жоюды тексеру", "Ішінде тапсырмасы бар жобаның жойылмайтынын тексеру.", "todo"),
    ("Тіркелу тесттерін қосу", "Логиннің бірегейлігін және құпиясөздің хештелуін тексеру.", "in_progress"),
    ("Таза дерекқорда іске қосу", "Миграцияларды орындап, үлгі деректерді жүктеу.", "todo"),
    ("Токенді жаңарту жолын жазу", "Access пен refresh токендеріне мысалдар қосу.", "todo"),
    ("Сүзу мен сұрыптауды тексеру", "Басымдықты, күйді және нәтижелер ретін тексеру.", "in_progress"),
    ("Кіру бетін жасау", "Кіру пішінін және қате хабарларын реттеу.", "done"),
    ("Мобильді нұсқаны тексеру", "Бағандар телефонда анық көрінетінін тексеру.", "todo"),
    ("Postman жинағын дайындау", "Сәтті сұраулар мен қате мысалдарын сақтау.", "in_progress"),
    ("Басымдық мәндерін тексеру", "API белгісіз мәндерді қабылдамайтынын тексеру.", "todo"),
    ("Қатысушылардың рұқсаттарын реттеу", "Жазба иесі мен әкімшіге тиесілі әрекеттерді белгілеу.", "in_progress"),
    ("Қорғау мәтінін дайындау", "Рөлдерді, аутентификацияны және модельдер байланысын түсіндіру.", "todo"),
    ("Тест дерекқорын қосу", "Миграцияларды орындап, деректерді тексеру.", "done"),
    ("Тапсырма пішінін қосу", "Карточканы жобамен, санатпен және мерзіммен байланыстыру.", "in_progress"),
    ("Қорғау сценарийін дайындау", "Тақтаны, API-ді және тесттерді көрсету ретін белгілеу.", "todo"),
]


class Command(BaseCommand):
    help = "Үш үлгі пайдаланушы мен демонстрациялық тақта жасайды."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Үлгі деректерді DEBUG=1 болғанда ғана жасауға болады.")
        password = getpass("Үш үлгі аккаунтқа ортақ құпиясөз енгізіңіз: ")
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        self.load(password)
        self.stdout.write(self.style.SUCCESS("Дайын. Пайдаланушылар: demo_member, demo_peer, demo_admin."))

    @transaction.atomic
    def load(self, password):
        user_model = get_user_model()
        people = {}
        for username in ("demo_member", "demo_peer", "demo_admin"):
            account, created = user_model.objects.get_or_create(
                username=username, defaults={"email": f"{username}@example.invalid"},
            )
            if created:
                account.set_password(password)
                if username == "demo_admin":
                    account.is_staff = True
                    account.is_superuser = True
                account.save()
            elif account.email != f"{username}@example.invalid" or not account.check_password(password):
                raise CommandError(f"{username} үлгі аккаунты бұрыннан бар. Құпиясөзді тексеріңіз.")
            people[username] = account
        group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
        people["demo_admin"].groups.add(group)
        projects = [
            Project.objects.get_or_create(owner=people["demo_member"], name="TaskFlow әзірлеу")[0],
            Project.objects.get_or_create(owner=people["demo_peer"], name="Сапаны тексеру")[0],
            Project.objects.get_or_create(owner=people["demo_member"], name="Қорғауға дайындық")[0],
        ]
        tags = [
            Category.objects.get_or_create(name=name, defaults={"color": color})[0]
            for name, color in (
                ("Әзірлеу", "purple"), ("Тексеру", "green"),
                ("Құжаттама", "blue"), ("Жоспарлау", "amber"),
            )
        ]
        for index, (title, description, status) in enumerate(TASKS):
            project = projects[index % len(projects)]
            Task.objects.get_or_create(
                title=title, project=project, owner=project.owner,
                defaults={
                    "description": description, "status": status, "category": tags[index % len(tags)],
                    "priority": ("medium", "high", "low")[index % 3],
                    "due_date": timezone.localdate() + timedelta(days=index % 9 + 1),
                },
            )
