# Campus Notification Platform System Design

This document details the system design, database architecture, scaling strategies, query optimization, asynchronous processing, and Priority Inbox implementation for the Campus Notification Platform.

---

## Stage 1: API Design & Real-Time Push Mechanism

### 1. REST API Endpoints & Contract
To support core actions for students to interact with notifications, the following REST API endpoints are designed with consistent JSON structures and query interfaces.

#### A. Fetch Notifications
Retrieve paginated, filterable notifications for the authenticated student.
* **HTTP Method**: `GET`
* **Path**: `/api/v1/notifications`
* **Headers**:
  * `Authorization: Bearer <token>`
  * `Accept: application/json`
* **Query Parameters**:
  * `limit` (int, default=10, max=50): Number of notifications to fetch.
  * `cursor` (string, optional): Cursor for keyset pagination.
  * `is_read` (boolean, optional): Filter by read status.
  * `type` (string, optional): Filter by notification type (`Event`, `Result`, `Placement`).
* **Response (Status Code: 200 OK)**:
  ```json
  {
    "notifications": [
      {
        "id": "e9c2b4c1-4091-4d10-8b1b-9fca2c89dbf5",
        "type": "Placement",
        "message": "CSX Corporation hiring process has commenced.",
        "isRead": false,
        "createdAt": "2026-06-07T12:00:00Z"
      }
    ],
    "pagination": {
      "nextCursor": "eyJDcmVhdGVkQXQiOiIyMDI2LTA2LTA3VDEyOjAwOjAwWiIsIkkiOiJlOWMyYjRjMS00MDkxLTRkMTAtOGIxYi05ZmNhMmM4OWRiZjUifQ=="
    }
  }
  ```

#### B. Mark Notifications as Read
Acknowledge receipt of one or more notifications.
* **HTTP Method**: `PATCH`
* **Path**: `/api/v1/notifications/read`
* **Headers**:
  * `Authorization: Bearer <token>`
  * `Content-Type: application/json`
* **Request Body**:
  ```json
  {
    "notificationIDs": [
      "e9c2b4c1-4091-4d10-8b1b-9fca2c89dbf5"
    ]
  }
  ```
* **Response (Status Code: 200 OK)**:
  ```json
  {
    "success": true,
    "updatedCount": 1,
    "message": "Notifications successfully marked as read"
  }
  ```

#### C. Get Unread Count
A lightweight endpoint for displaying an unread count badge in UI headers.
* **HTTP Method**: `GET`
* **Path**: `/api/v1/notifications/unread-count`
* **Headers**:
  * `Authorization: Bearer <token>`
* **Response (Status Code: 200 OK)**:
  ```json
  {
    "unreadCount": 14
  }
  ```

---

### 2. Real-Time Push Notification Mechanism
To deliver notifications to students in real-time when they are logged in, we evaluate two main mechanisms:
1. **WebSockets** (Bidirectional persistent TCP connection)
2. **Server-Sent Events (SSE)** (Unidirectional server-to-client stream over standard HTTP)

#### Recommendation: Server-Sent Events (SSE)
Since campus notifications are strictly unidirectional (server pushing updates to the client) and clients do not need to send messages back over the same channel, **SSE is the optimal choice**.

* **Why SSE?**
  * **Lightweight**: Uses standard HTTP/1.1 or HTTP/2 transport without custom protocol handshake.
  * **Built-in Reconnection**: Browser client automatically attempts reconnection with exponential backoff if dropped, sending the `Last-Event-ID` header so the server can push missed events.
  * **HTTP/2 Multiplexing Friendly**: Under HTTP/2, a single TCP connection handles all requests, avoiding the browser limit of 6 SSE connections.
  * **Lower Complexity**: Simple text/event-stream format, making it easier to scale behind reverse proxies and load balancers.

* **SSE Mechanism Architecture**:
  1. Student logs in, and the browser opens a connection to `GET /api/v1/notifications/stream`.
  2. The server keeps the HTTP response stream open (Header: `Content-Type: text/event-stream`).
  3. When a new notification event occurs (e.g., HR triggers Placement notification), a message is published to Redis Pub/Sub.
  4. The notification service instances subscribed to Redis capture this event and write it to the respective student's active SSE connection stream:
     ```text
     event: notification
     id: 1780816726
     data: {"id": "e9c2b4c1...", "type": "Placement", "message": "New placement drive"}
     ```

---

## Stage 2: Database Schema & Scaling

### 1. Storage Selection: PostgreSQL (Relational Database)
We suggest **PostgreSQL** for storing notification data.
* **ACID Compliance**: Crucial for tracking read/unread status to ensure students never miss critical updates due to race conditions.
* **Rich Indexing**: Support for composite and partial indexes makes retrieving unread notifications for individual students sub-millisecond.
* **JSONB Capabilities**: Enables storing semi-structured metadata (e.g., event links, attachments, target groups) without complicating the table schema.

---

### 2. Database Schema (SQL DDL)

```sql
-- Create Enum for Notification Type
CREATE TYPE notification_type AS ENUM ('Event', 'Result', 'Placement');

-- Students table
CREATE TABLE students (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Notifications table
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    type notification_type NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Indices for performance (discussed in Stage 3)
CREATE INDEX idx_notifications_student_unread 
ON notifications (student_id, created_at DESC) 
WHERE is_read = FALSE;
```

---

### 3. Core Database Queries
* **Fetch unread notifications for student 1042**:
  ```sql
  SELECT id, type, message, created_at 
  FROM notifications 
  WHERE student_id = 1042 AND is_read = FALSE
  ORDER BY created_at DESC;
  ```
* **Mark notification as read**:
  ```sql
  UPDATE notifications 
  SET is_read = TRUE 
  WHERE id = 'e9c2b4c1-4091-4d10-8b1b-9fca2c89dbf5' AND student_id = 1042;
  ```

---

### 4. Database Scaling & Volume Mitigation
As the volume of notifications grows (e.g., millions of records), the following strategies mitigate degradation:

1. **Table Partitioning**:
   * Partition the `notifications` table by range on the `created_at` column (e.g., monthly partitions).
   * **Benefit**: Keeping the active table size small speeds up indexes. Old partitions can be archived or detached and loaded into cold storage/data lakes (e.g., S3/BigQuery) without locking active student data.
2. **Partial Indexing**:
   * Instead of indexing the entire table, index only unread records (`WHERE is_read = FALSE`). Since the read-to-unread ratio is extremely high, this keeps index size tiny, keeping it entirely in RAM.
3. **Read/Write Splitting**:
   * Redirect read traffic (fetching notifications) to Read Replicas, leaving the primary database dedicated to writes (new notifications).

---

## Stage 3: Query Optimization Analysis

### 1. Analysis of the Slow Query
**Slow Query**:
```sql
SELECT * FROM notifications WHERE studentID = 1042 AND isRead = false ORDER BY createdAt DESC;
```

#### Why is this query slow at scale (5,000,000 notifications)?
1. **Full Table Scan**: Without a composite index, PostgreSQL must perform a sequential scan of the 5,000,000 rows to find matches for `studentID = 1042` and `isRead = false`.
2. **Expensive Sort**: Sorting by `createdAt DESC` requires retrieving matching rows and sorting them in-memory (using temp files if memory limits are exceeded), adding major CPU and disk I/O overhead.
3. **Over-fetching (`SELECT *`)**: Fetches all columns, which consumes more network bandwidth and prevents the database from performing index-only scans.

#### Proposed Improvement & Index:
Create a composite partial index:
```sql
CREATE INDEX idx_notifications_student_unread 
ON notifications (student_id, created_at DESC) 
WHERE is_read = FALSE;
```
* **Why this index works**:
  * **Partial Indexing**: Only contains rows where `is_read` is false. This keeps the index extremely small, fitting easily in RAM even with millions of total records.
  * **Composite Key Structure**: Filters directly by `student_id` and has rows pre-sorted by `created_at DESC` inside the index. The database can perform a fast index-seek and return the pre-sorted list without any sorting overhead.
  * **Computation Cost**: Reduces search complexity from $O(N)$ sequential scan to $O(\log M)$ index search, where $M$ is the number of unread notifications (typically $< 100$ per student).

---

### 2. Analysis of "Index Every Column" Advice
Suggesting to add indexes on every column is **ineffective and dangerous** for the following reasons:
1. **Write Performance Penalty**: Every insert, update, or delete operation on the table requires modifying every index on that table. This drastically slows down writes.
2. **Storage and RAM Bloat**: Indexes consume massive storage. If database indexes exceed buffer pool capacity (RAM), disk thrashing occurs, slowing down both reads and writes.
3. **Optimizer Inefficiency**: Too many single-column indexes confuse the query planner. PostgreSQL can typically use only one index per table scan (or merge them, which is slow), rendering the extra indexes useless for multi-filter queries.

---

### 3. Query to find students receiving Placement notifications in the last 7 days:
```sql
SELECT DISTINCT student_id 
FROM notifications 
WHERE type = 'Placement' 
  AND created_at >= NOW() - INTERVAL '7 days';
```
* **Index Support**: A composite index on `(type, created_at, student_id)` enables a fast index-only scan, entirely avoiding hitting the main table disk blocks.

---

## Stage 4: Read Performance & Caching

If notifications are fetched on every page load for 50,000 active students, the database will experience high read pressure. We implement **Redis** as a caching layer to absorb this.

### Caching Architecture (Cache-Aside Pattern)
1. When a client requests notifications, the application first checks Redis using the key: `student:unread_notifications:{student_id}`.
2. **Cache Hit**: If present, return cached list immediately, bypassing the DB.
3. **Cache Miss**: If absent, query the PostgreSQL database (using our optimized partial index). The result is written back to Redis and returned to the client.
4. **Cache Invalidation**:
   * When a new notification is inserted for a student, delete or prepend to the cache key `student:unread_notifications:{student_id}`.
   * When a student marks notifications as read, invalidate the key.
   * Set a time-to-live (TTL) of 30 minutes on all cache keys to act as a fallback safety measure.

### Trade-offs of Caching Strategies
* **Cache-Aside (Recommended)**:
  * *Pros*: Simple, database failures don't crash the read cache, resilient to cache misses.
  * *Cons*: Application must handle database sync. First read is slow (cache miss).
* **Write-Through**:
  * *Pros*: Cache is always up-to-date; no stale data.
  * *Cons*: High write latency since the app must write to both cache and DB.
* **Write-Behind (Write-Back)**:
  * *Pros*: Extremely fast writes (app writes to cache and returns; cache updates DB asynchronously).
  * *Cons*: High risk of data loss if the cache server crashes before flushing to the DB.

---

## Stage 5: Write Performance & Queueing (HR Notify All)

### 1. Critique of the Synchronous Loop Pseudocode
The proposed synchronous loop:
```python
function notify_all(student_ids: array, message: string):
    for student_id in student_ids:
        send_email(student_id, message)      # calls Email API (network I/O)
        save_to_db(student_id, message)      # DB insert
        push_to_app(student_id, message)     # Real-time SSE push
```

#### Major Shortcomings:
1. **Network I/O Latency**: Sending an email via an external API typically takes `100ms - 500ms`. For 50,000 students, the loop will take between **1.4 and 7 hours** to complete!
2. **No Fault Tolerance**: If the loop fails (e.g., connection timeout at 200th email), the execution halts. There is no resume mechanism, resulting in half the students getting emails, some getting duplicates, and others getting nothing.
3. **Poor Database Performance**: Doing single `INSERT` statements in a loop triggers 50,000 separate DB roundtrips and transactions, creating severe disk I/O bottlenecks.
4. **Connection Exhaustion**: The HTTP and DB connections remain open for the duration of the loop, starving other requests.

---

### 2. Redesigned Architecture
To make this process reliable, robust, and completed in seconds, we must decouple the notification generation from the delivery using an **Asynchronous Message Queue** (e.g., Celery/RabbitMQ or BullMQ/Redis) and **Bulk Database Inserts**.

#### Proposed Workflow:
1. The HR clicking "Notify All" sends a request to the server.
2. The server generates a single batch insert query to save the notifications for all 50,000 students in bulk, taking less than 1 second.
3. The server publishes a task to the message queue containing the message details and student target criteria.
4. The API response returns immediately (Status: 202 Accepted), providing a status tracking token.
5. Asynchronous background workers consume tasks from the queue in parallel, sending emails using concurrent batching, exponential backoffs, and automated retry logic for failures.

#### Revised Pseudocode:
```python
# API Endpoint Handler (Immediate Response)
def handle_notify_all_api(student_ids: list, message: string):
    # 1. Bulk insert notification records in database (Batches of 5000)
    bulk_db_insert_notifications(student_ids, message, type='Placement')
    
    # 2. Publish batch push tasks to Queue
    for batch in chunk_list(student_ids, chunk_size=1000):
        publish_task_to_queue("send_batch_notifications", {
            "student_ids": batch,
            "message": message
        })
        
    return {"status": "Accepted", "message": "Notification dispatch started"}

# Queue Worker Consumer
@queue_worker.task(bind=True, max_retries=3, default_retry_delay=60)
def send_batch_notifications(self, student_ids: list, message: string):
    for student_id in student_ids:
        try:
            # Send Email
            email_client.send_email(student_id, message)
            
            # Send In-App Real-time Push (publish to Redis Pub/Sub for SSE)
            redis_pubsub.publish(f"channel:student:{student_id}", {
                "type": "Placement",
                "message": message
            })
        except EmailSendError as e:
            # Handle logging via Logging Middleware
            Log("backend", "error", "cron_job", f"Email delivery failed for student {student_id}: {str(e)}")
            # Push failed recipient to dead-letter queue or retry queue
            publish_task_to_queue("retry_single_email", {"student_id": student_id, "message": message, "retry_count": 0})
```

---

## Stage 6: Priority Inbox Implementation

### 1. Priority Criteria
Priority is determined by **Weight** (primary key) and **Recency** (secondary key).
* **Weights**: `Placement` = 3, `Result` = 2, `Event` = 1
* **Recency**: Determined by descending order of `Timestamp`.

---

### 2. High-Efficiency Sorting Algorithm (Real-time Streaming)
To maintain the top 10 notifications efficiently as new notifications arrive continuously:
* **Inefficient Approach**: Fetching all notifications from database/API and sorting them on each new arrival takes $O(N \log N)$ time, which is wasteful.
* **Efficient Approach (Min-Heap of size N)**:
  * We maintain a **Min-Heap** of size $N=10$.
  * The heap is ordered by our priority key `(Weight, Timestamp)`.
  * The root of the Min-Heap always contains the elements with the *lowest* priority among the top 10.
  * When a new notification arrives:
    1. If the heap has fewer than 10 elements, push it directly ($O(\log N)$).
    2. If the heap has 10 elements, compare the new notification's priority with the heap's root (lowest priority).
    3. If the new notification has a higher priority than the root:
       * Pop the root off the heap.
       * Push the new notification onto the heap.
       * This reorganizes the heap in $O(\log N)$ time.
    4. If it has a lower or equal priority, discard it immediately ($O(1)$).
  * This ensures we maintain the top 10 in $O(\log N)$ time per incoming record rather than sorting the whole list.
