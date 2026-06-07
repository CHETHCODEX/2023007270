# Backend Assessment Workspace

This repository contains the completed deliverables for the backend developer assessment. The project consists of two FastAPI microservices and a shared logging middleware library, fully integrated with a central evaluation server.

---

## Repository Structure

* `backend-assessment/logging_middleware/`: Reusable package for sending logs directly to the central logging server, featuring a dynamic token manager.
* `backend-assessment/vehicle_scheduler/`: Microservice implementing a 0-1 Knapsack Dynamic Programming algorithm to optimize vehicle maintenance schedules.
* `backend-assessment/notification_app_be/`: Microservice implementing a Priority Inbox algorithm to fetch and order notifications by weight and recency.
* `backend-assessment/notification_system_design.md`: Detailed system design documentation for the notification platform (Stages 1 to 6).

---

## Getting Started

### Prerequisites
* Python 3.11+
* Virtual environment (already scaffolded in the repository)

### Installation
Activate the virtual environment and install the required dependencies:
```bash
# Windows PowerShell
.\venv\Scripts\Activate.ps1

# Install requirements
pip install -r requirements.txt
```

---

## Running the Microservices

Both services can be run locally using `uvicorn`:

### 1. Vehicle Scheduler Microservice (Port 8000)
```bash
uvicorn backend-assessment.vehicle_scheduler.app.main:app --port 8000 --host 127.0.0.1
```
* **Endpoint**: `GET http://127.0.0.1:8000/schedule/all`
* **Purpose**: Fetches active depots and vehicles, calculates the optimal subsets for each depot, and returns the schedule.

### 2. Notifications Microservice (Port 8001)
```bash
uvicorn backend-assessment.notification_app_be.app.main:app --port 8001 --host 127.0.0.1
```
* **Endpoint**: `GET http://127.0.0.1:8001/priority-notifications?n=10`
* **Purpose**: Fetches active notifications, prioritizes them based on type (Placement > Result > Event) and timestamp recency, returning the top `n`.

---

## Output Screenshots

### 1. Vehicle Scheduler Optimal Allocation
Below is a screenshot of the Postman response showing the optimal knapsack scheduling for all depots:

![Vehicle Scheduler Output](backend-assessment/vehicle_scheduler/screenshots/postman_schedule_all.png)

### 2. Priority Notifications Output
Below is a screenshot of the Postman response showing the top 10 prioritized notifications:

![Priority Notifications Output](backend-assessment/notification_app_be/screenshots/postman_priority_notifications.png)
