# Artikate Studio Backend Developer Assessment - Answers

## Section 1: Diagnose a Broken System

### Incident Investigation Log
1. **Initial Verification**: Verified the reported issue by inspecting the API endpoint `/api/orders/summary/`. Confirmed that it was taking an excessive amount of time (timeout) for users with a large number of orders (>200), whereas it responded quickly before.
2. **Database & Query Analysis**: The endpoint simply fetches orders using `Order.objects.filter(user=request.user)`. I noticed the serializer `OrderSummarySerialier` was accessing `product.name` and `product.price`. This raised an immediate red flag for an N+1 query issue.
3. **Verification with Tools**: I integrated Django Silk (`SILKY_PYTHON_PROFILER = True`) to monitor the SQL queries being executed. The profiler confirmed that for 250 orders, Django was making 1 query to fetch the orders and 250 separate queries to fetch the associated `Product` for each order.
4. **Conclusion**: The root cause was definitively identified as an N+1 query issue, caused by the serializer traversing the `product` foreign key without `select_related` being used in the queryset.

### Root Cause Category
**N+1 Query Issue**. The ORM lazy-loaded the `product` relationship. When the serializer evaluated `source='product.name'` and `source='product.price'`, it forced Django to execute a separate `SELECT` query for every single order in the loop.

### Fix Explanation
I updated the queryset from:
`orders = Order.objects.filter(user=request.user)`
to:
`orders = Order.objects.filter(user=request.user).select_related('product')`

By using `select_related('product')`, Django performs a single SQL `INNER JOIN` query to fetch both the orders and their associated products at the database level. When the serializer accesses `product.name`, the data is already populated in memory, completely eliminating the N+1 problem and dropping the query count from 251 to 1. 

---

## Section 2: Design a Rate-Limited Async Job Queue

### SIGKILL Handling in Celery
If a Celery worker process receives a `SIGKILL` (e.g., OOM killer, node crash, abrupt termination), the worker dies instantly without a chance to gracefully shut down. Normally, Celery acknowledges (`ACK`) a task as soon as the worker receives it. If the worker is killed mid-execution, the task is lost because the broker already considers it completed.

To handle this, my implementation uses `acks_late=True` and `reject_on_worker_lost=True`. 
- **`acks_late=True`**: This tells Celery to acknowledge the task only *after* the execution returns successfully. 
- **`reject_on_worker_lost=True`**: If the worker dies unexpectedly, the unacknowledged task is requeued back into the Redis broker. Another worker will eventually pick it up, guaranteeing no jobs are permanently lost (at-least-once delivery).

---

## Section 3: Multi-Tenant Data Isolation

### Thread-Local Failure Modes in Async Django
Using `threading.local()` for tenant context is safe in standard, synchronous Django (WSGI) because each request gets its own dedicated OS thread. However, in async Django (ASGI), a single thread can handle multiple concurrent requests using an event loop and coroutines. 

**Failure Mode**: If you use `threading.local()` in an async view, the tenant context will leak across requests. When a coroutine yields (e.g., `await db_call()`), the event loop switches to another request. Because they share the same underlying OS thread, Request B might inadvertently read or overwrite the tenant ID set by Request A. This completely breaks tenant isolation and can result in data exposure.

**The Fix**: To make it safe for async, I would replace `threading.local()` with Python's `contextvars.ContextVar`. Context variables natively understand async execution contexts. They ensure that the state (tenant ID) remains strictly isolated and bound to the specific coroutine/task running the request, effectively preventing cross-request data leaks.

---

## Section 4: Written Architecture Review

### Question A — Django Admin Performance
To investigate and fix the slow-loading Django admin page with 500,000+ records, I would look at:
1. **Unoptimized Related Fields (N+1)**: If the `list_display` includes `ForeignKey` fields, the admin performs an N+1 query. **Fix**: Override the `get_queryset` method on the `ModelAdmin` to include `.select_related('foreign_key_field')` or define `list_select_related = True` to fetch them in a single join query.
2. **Slow `COUNT(*)` for Pagination**: Django's default Paginator performs a `SELECT COUNT(*)` on the table to calculate total pages. In large PostgreSQL/MySQL tables, this requires a full table scan and is extremely slow. **Fix**: Replace the default paginator by overriding `paginator = MyCustomPaginator` in the `ModelAdmin`. The custom paginator can bypass the exact count and use a fast estimate (e.g., `EXPLAIN` or table statistics), or just limit the total count.
3. **Expensive Search Queries**: If `search_fields` is enabled, Django performs `ILIKE` or `LIKE '%term%'` queries, which cannot use standard B-tree indexes and require full table scans. **Fix**: Limit the searchable fields to exact matches (`=field`), create specialized Trigram indexes (`pg_trgm`) using `GinIndex` for text search, or use a dedicated full-text search backend (e.g., Elasticsearch).

### Question C — File Upload Security
Five distinct attack vectors and their mitigations at the Django layer:
1. **Malicious Executable Execution**: An attacker uploads a `.php` or `.py` file that the webserver executes. **Mitigation**: Store uploads securely using Django's `FileSystemStorage` outside the web root (or use S3) so they cannot be executed. Never serve media files directly via the application server without forcing a safe `Content-Disposition`.
2. **Path Traversal (Overwriting System Files)**: An attacker uses filenames like `../../../etc/passwd` to overwrite critical files. **Mitigation**: Rely on Django's default `Storage` backends, which use `os.path.basename` and `django.utils.text.get_valid_filename` to sanitize filenames and strip path manipulation sequences.
3. **Denial of Service (DoS) via Large Files**: Attackers upload massive files to exhaust disk space or memory. **Mitigation**: Enforce strict limits using `DATA_UPLOAD_MAX_MEMORY_SIZE` and `FILE_UPLOAD_MAX_MEMORY_SIZE` in Django settings, and validate the `file.size` in the `clean()` method of Django Forms/Serializers.
4. **MIME Type Spoofing**: An attacker renames `malware.exe` to `image.png` to bypass extension checks. **Mitigation**: Do not rely on `request.FILES['file'].content_type`. Use a robust library like `python-magic` within the Django validator to inspect the actual file signature (magic bytes) to verify its true MIME type.
5. **Cross-Site Scripting (XSS) via SVG/HTML**: An attacker uploads an HTML or SVG file containing malicious JavaScript, which executes when another user opens it. **Mitigation**: Restrict allowed extensions using Django's `FileExtensionValidator`. For images, use a library like `Pillow` to open and re-save the image, which naturally strips out embedded malicious payloads.
