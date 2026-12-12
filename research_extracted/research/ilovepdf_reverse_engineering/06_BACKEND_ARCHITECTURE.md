# 06 — Backend Architecture Reconstruction & Engineering Design

This document details the observable backend architecture of iLovePDF and translates it into an equivalent, production-ready system architecture designed specifically for **Yashraj Images**, utilizing **FastAPI**, **Celery**, and **Redis**.

---

## 1. High-Level Architecture Topology

The Yashraj Images backend architecture mirrors iLovePDF's separation of concerns, decoupling fast HTTP ingress and client communication from heavy asynchronous compute workers:

```
[ Web Browser Client ]
         |
         |  (1) Upload File / Submit Task Options
         v
+-------------------------------------------------------------------+
|                     FastAPI API Gateway                           |
|  - Request authentication & rate limiting (Redis Token Bucket)   |
|  - MIME-type & magic byte validation                              |
|  - Temporary workspace allocation (/tmp/yashraj/{task_id}/)       |
|  - Task dispatching to Celery message broker                     |
+-------------------------------------------------------------------+
         |                                                 ^
         | (2) Enqueue Job                                 | (5) Poll Status
         v                                                 |
+--------------------+                             +--------------------+
|    Redis Broker    |                             | Redis Result Store |
|  (Queue: 'pdf_job')|                             | (Task metadata)    |
+--------------------+                             +--------------------+
         |                                                 ^
         | (3) Pull Task                                   | (4) Write Status
         v                                                 |
+-------------------------------------------------------------------+
|                     Celery Worker Pool                            |
|  - PyMuPDF / pikepdf / pdfplumber engines                        |
|  - LibreOffice / Tesseract / Playwright subprocess isolation      |
|  - Resource limits (memory, execution timeout)                   |
|  - Output serialization & cleanup scheduling                     |
+-------------------------------------------------------------------+
         |
         | (6) Download File (Direct HTTP Stream)
         v
[ Client receives .pdf or .zip ]
```

---

## 2. Component Specifications

### 2.1. Ingress & Upload Handling
- **Streaming Uploads:** To handle multi-megabyte PDFs efficiently without exhausting server RAM, FastAPI handles incoming multipart file streams via asynchronous chunked spooling (`aiofiles` or spooling to `/tmp/yashraj/uploads/{task_id}/input_{idx}.pdf`).
- **Chunked Upload Pipeline (Optional for large files):**
  - Clients can upload slices with `chunk` and `chunks` indices.
  - The API server appends slices directly to disk. Once $\text{chunk} == \text{chunks} - 1$, the complete file is validated.
- **Task Identity Allocation:** Every session or upload batch is assigned a cryptographically random, collision-resistant UUID v4 (`task_id`), establishing a dedicated temporary sandbox on disk:
  ```
  /tmp/yashraj_tasks/{task_id}/
  ├── input/
  │   ├── input_0.pdf
  │   └── input_1.pdf
  ├── output/
  │   └── result.pdf
  └── metadata.json
  ```

### 2.2. Task Queue Architecture (Celery + Redis)
- **Queue Topology:**
  To ensure fast tasks (Merge, Split, Rotate, Page Numbers) are never starved by heavy compute tasks (OCR, LibreOffice conversions, HTML to PDF), tasks are partitioned across prioritized Celery queues:
  - `queue_fast`: Merge, Split, Rotate, Crop, Page Numbers, Watermark, Protect, Unlock (Concurrency: $2 \times \text{CPU cores}$).
  - `queue_heavy`: Compress, Edit, PDF to JPG, Redact, Compare, Forms (Concurrency: $1 \times \text{CPU cores}$).
  - `queue_external`: Word/Excel/PPT to PDF (LibreOffice), OCR (Tesseract), HTML to PDF (Playwright) (Concurrency: Capped at 2–4 workers to prevent memory exhaustion).

### 2.3. Asynchronous Progress Tracking & State Machine
Every task moves through a strictly defined state machine stored in Redis with a 2-hour TTL:

| State | Trigger | Description |
| :--- | :--- | :--- |
| `UPLOADED` | FastAPI upload handler | Files saved to disk; task registered with options. |
| `PENDING` | Task pushed to Celery | Job is waiting in Redis queue for an available worker. |
| `PROCESSING` | Celery worker starts | Worker has acquired lock; processing engine active. |
| `PROGRESS` | Worker milestone update | Progress integer ($0–100\%$) and current page emitted. |
| `SUCCESS` | File generation complete | Output file written; size and download URL ready. |
| `FAILURE` | Unhandled error | Error code and client-friendly message recorded. |

### 2.4. Download Delivery
- Once status reaches `SUCCESS`, the client requests `/api/v1/download/{task_id}`.
- FastAPI delivers the file using `FileResponse` or `StreamingResponse` with:
  - `Content-Disposition: attachment; filename="{output_filename}"`
  - `Content-Type: application/pdf` (or `application/zip`)
  - `Content-Length` header enabled to allow browser download progress bars.

### 2.5. Automated Workspace Lifecycle & File Cleanup
To maintain privacy, security, and disk capacity, the system guarantees automated cleanup:
1. **Immediate Download Cleanup (Optional):** Upon successful download, client can emit `DELETE /api/v1/task/{task_id}` to immediately wipe the temporary directory.
2. **Scheduled Redis / Celery Cleanup:**
   - Every completed or failed task automatically schedules a delayed Celery task:
     `cleanup_task.apply_async(args=[task_id], countdown=3600)` (1 hour TTL).
   - A background cron/daemon sweeps `/tmp/yashraj_tasks/` every 15 minutes, forcefully unlinking any directory whose last modified timestamp exceeds 2 hours.

---

## 3. Resource Management & Security Isolation

1. **Subprocess Isolation:**
   - External binaries (LibreOffice, Ghostscript, Tesseract) run inside restricted subprocess boundaries with explicit CPU timeouts:
     ```python
     subprocess.run(cmd, timeout=60, check=True)
     ```
   - LibreOffice runs with isolated user profiles:
     `-env:UserInstallation=file:///tmp/yashraj_tasks/{task_id}/libreoffice_profile`
2. **Memory Throttling:**
   - Celery workers are configured with `--max-memory-per-child=500000` (500 MB) to immediately recycle worker processes after heavy tasks, eliminating memory fragmentation and memory leaks.
3. **Ghostscript Sandboxing:**
   - When Ghostscript is invoked for PDF/A or compression, `-dSAFER` is strictly enforced to prevent arbitrary file system read/writes.
