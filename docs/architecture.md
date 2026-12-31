# Architecture

The API is deliberately small: a client, a freelancer, a project and a proposal. The goal is to make a business invariant testable at both the API and database boundary.

## Request flow

```mermaid
flowchart LR
  A[REST client] --> B[JWT authentication]
  B --> C[Role and object permission]
  C --> D[Serializer validation]
  D --> E[Transactional domain operation]
  E --> F[(Relational database)]
  F --> G[Response serializer]
```

## Domain model

```mermaid
erDiagram
    USER ||--o{ PROJECT : owns
    USER ||--o{ PROPOSAL : submits
    PROJECT ||--o{ PROPOSAL : receives
    USER {
      int id
      string user_type
    }
    PROJECT {
      int id
      string title
      int client_id
    }
    PROPOSAL {
      int id
      int project_id
      int freelancer_id
      decimal proposed_price
      string status
    }
```

## Proposal state machine

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> accepted: owner accepts
    pending --> rejected: owner rejects or another wins
    accepted --> [*]
    rejected --> [*]
```

Accepting a pending proposal runs in a transaction. The operation locks the project row where the database supports row locks and rejects the remaining pending proposals. The model's conditional unique constraint is the final safeguard against two accepted proposals for the same project. A second proposal from one freelancer or a non-positive price is also forbidden by the database.

SQLite makes the portfolio example easy to run locally. Its locking behavior differs from PostgreSQL; production concurrency and load testing require the intended deployment database.
