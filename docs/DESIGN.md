# System design (Mermaid diagrams)

## Use cases
```mermaid
flowchart LR
 C[Citizen] --> R((Report issue))
 C --> T((Track own report / reopen))
 C --> N((Read notifications))
 O[Department officer] --> D((Manage own department reports))
 A[Administrator] --> U((Manage accounts and assignments))
 A --> D
 A --> L((Review audit logs))
```
## Component architecture
```mermaid
flowchart TD
 B[Browser: HTML CSS JS] -->|HTTP and CSRF| F[Flask routes]
 F --> S[services.py: priority distance hotspots]
 F --> O[operations.py: scope SLA notifications]
 F --> U[user_management.py]
 F --> DB[database.py / SQLite]
 O --> DB
 U --> DB
 B --> M[Leaflet / OpenStreetMap tiles]
 F --> T[trends.py: complaint analytics]
 F --> P[Private photo storage]
```
## Complaint submission and progress sequence
```mermaid
sequenceDiagram
 actor Citizen
 participant Flask
 participant Rules
 participant SQLite
 actor Officer
 Citizen->>Flask: Submit form and photo
 Flask->>Rules: Validate and score
 Flask->>SQLite: Insert complaint and history
 Flask-->>Citizen: Reference
 Officer->>Flask: Update assigned report
 Flask->>SQLite: Check department and update status, history, notification
 Citizen->>Flask: Open notifications
 Flask-->>Citizen: Own updates
```
## ERD
```mermaid
erDiagram
 USERS ||--o{ COMPLAINTS : submits
 USERS ||--o{ NOTIFICATIONS : receives
 USERS ||--o{ HISTORY : acts
 COMPLAINTS ||--o{ HISTORY : records
 USERS { int id PK
 string role
 string department
 int auth_version
 }
 COMPLAINTS { int id PK
 string ref UK
 int user_id FK
 string department
 string status
 int score
 string address
 }
 HISTORY { int id PK
 int complaint_id FK
 int actor FK
 string status
 }
 NOTIFICATIONS { int id PK
 int user_id FK
 string ref
 int seen
 }
```
Notification ref is a logical reference, not a database foreign key. Audit actor is also a logical reference. Department is a controlled string rather than a separate table.
## State diagram
```mermaid
stateDiagram-v2
 [*] --> Submitted
 Submitted --> Assigned
 Assigned --> InProgress
 InProgress --> Resolved
 Resolved --> Reopened
 Reopened --> Assigned
```
Officer follows these transitions except reopening; citizen can reopen own resolved report; administrator can override any valid status. Same-status progress notes are supported for open reports.
