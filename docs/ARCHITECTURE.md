# TaskFlow архитектурасы

Тапсырмалар тақтасы Django шаблондарынан тұрады. Тақтадағы JavaScript пен Postman бір REST API-ге сұрау жібереді, сондықтан екеуіне де бірдей рұқсат ережелері қолданылады. SQLite алғашқы практикалар мен жылдам іске қосуға, PostgreSQL контейнерлік іске қосуға арналған.

```mermaid
flowchart TB
    Browser["Браузердегі тақта"] -->|Сессия және CSRF| API["Django REST Framework"]
    Postman["Postman"] -->|JWT| API
    Administrator["Django басқару панелі"] --> ORM["Модельдер және ORM"]
    API --> Guards["Сериализаторлар және рұқсаттар"]
    Guards --> ORM
    ORM --> PG[("Docker ішіндегі PostgreSQL")]
    ORM --> SQLite[("Оқу үшін SQLite")]
```

## Деректердің ER-диаграммасы

```mermaid
erDiagram
    USER ||--o{ PROJECT : "иелік етеді"
    USER ||--o{ TASK : "иелік етеді"
    PROJECT ||--o{ TASK : "қамтиды"
    CATEGORY o|--o{ TASK : "топтастырады"
    USER o|--o{ TASK : "орындайды"
    PROJECT ||--o{ PROJECT_INVITATION : "шақырады"
    USER ||--o{ PROJECT_INVITATION : "қабылдайды"
    TASK ||--o{ CHECKLIST_ITEM : "бөлінеді"
    TASK ||--o{ COMMENT : "талқыланады"
    USER ||--o{ COMMENT : "жазады"
    USER {
        bigint id PK
        varchar username UK
        varchar email
        varchar password
    }
    PROJECT {
        bigint id PK
        bigint owner_id FK
        varchar name
        text description
        datetime created_at
    }
    TASK {
        bigint id PK
        bigint owner_id FK
        bigint project_id FK
        bigint category_id FK
        bigint assignee_id FK
        varchar title
        text description
        varchar status
        varchar priority
        date due_date
        datetime created_at
    }
    PROJECT_INVITATION {
        bigint id PK
        bigint project_id FK
        bigint recipient_id FK
        varchar status
        datetime created_at
    }
    CHECKLIST_ITEM {
        bigint id PK
        bigint task_id FK
        varchar title
        boolean completed
    }
    COMMENT {
        bigint id PK
        bigint task_id FK
        bigint author_id FK
        text body
        datetime created_at
    }
    CATEGORY {
        bigint id PK
        varchar name UK
        varchar color
    }
```

`password` өрісі құпиясөздің хешін сақтайды. Әр тапсырма бір жобаға тиесілі және оның бір иесі бар. Санат пен мерзім міндетті емес. Бір жобаға бірнеше тапсырма қосылады. Қатысушы шақыруды қабылдағаннан кейін топқа кіреді. Тапсырмаға орындаушы, тексеру тармақтары және пікірлер қосуға болады.
