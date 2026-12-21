# Synchronization and Communication Patterns in System Design

This note explains four closely related ideas:

1. **Synchronous vs. asynchronous communication**
2. **Polling vs. push communication**
3. **Short polling vs. long polling**
4. **When to choose each approach**

The examples use a client and a server. The **client** may be a web browser, mobile app, or another service. The **server** receives requests, performs work, and returns responses.

---

## 1. Synchronous vs. Asynchronous Communication

### Synchronous communication

Synchronous communication means that the caller sends a request and waits for the result before continuing.

```text
Client                 Server
  | ---- request ------> |
  |                      | process request
  | <----- response ----- |
  | continue working     |
```

The client and server communicate in a request-response sequence. The caller is usually blocked, or at least must wait for this particular operation to finish.

### Simple example

When a user logs in:

1. The browser sends the username and password.
2. The server checks the credentials.
3. The server returns success or failure.
4. The browser displays the result.

The browser needs the answer before it can decide what to show next, so this is a natural synchronous operation.

### Advantages

- Easy to understand and implement.
- The result is available immediately in the same flow.
- Errors are usually easy to return to the caller.
- Appropriate when the caller cannot continue without the result.

### Disadvantages

- The caller may wait for a slow operation.
- A long-running operation can keep a connection, thread, or request open.
- Temporary server or network problems can make the whole request fail.
- It is not ideal for work that may take minutes or hours.

---

### Asynchronous communication

Asynchronous communication means that the caller starts an operation and does not need to wait for the final result immediately.

The server may acknowledge the request first and complete the work later. The result can be delivered through a callback, message queue, webhook, polling, push notification, or another event mechanism.

```text
Client                 Server                 Worker
  | ---- start job ----> |                       |
  | <--- accepted ------- |                       |
  | continue working     | ---- queue job ------> |
  |                       |                       | process later
  | <--- result/event ---------------------------- |
```

### Simple example

A user uploads a large video for processing:

1. The client uploads the video.
2. The server returns a job ID immediately, such as `job-123`.
3. A background worker converts the video.
4. The client later learns that the job is complete.

The client does not keep the original request open while the video is being converted.

### Advantages

- The caller is not blocked by slow work.
- Long-running jobs can be retried or processed by background workers.
- The system can absorb traffic using queues.
- Services can be more loosely coupled.

### Disadvantages

- More difficult to understand and debug.
- The caller must track job state or correlation IDs.
- Results may arrive later, out of order, or more than once.
- The system needs rules for retries, timeouts, duplicate messages, and failures.

### Important distinction

**Synchronous/asynchronous** describes whether the caller waits for the operation to finish.

**Polling/push** describes how the client learns about a result or event.

They are related, but they are not the same thing.

For example:

- An asynchronous job can use **polling**: start a job, then periodically ask for its status.
- An asynchronous job can use **push**: start a job, then receive a webhook when it finishes.
- A synchronous HTTP request can technically use a push-like server stream, but the request is still open while waiting, so it is usually treated as a waiting/request-response flow.

---

## 2. Polling vs. Push

### Polling

Polling means that the client repeatedly asks the server whether something has changed.

```text
Client                 Server
  | ---- status? ------> |
  | <--- not ready ------ |
  |                      |
  | ---- status? ------> |
  | <--- not ready ------ |
  |                      |
  | ---- status? ------> |
  | <--- ready + data --- |
```

The client controls when requests are sent. The server does not need to start a connection to the client.

### Example

After starting a report-generation job, the client asks:

```text
GET /reports/job-123/status
```

Possible responses:

```json
{ "status": "processing" }
```

Later:

```json
{ "status": "completed", "downloadUrl": "/reports/job-123/file" }
```

### Push

Push means that the server sends an event or update to the client when it has new information. The client does not need to ask repeatedly.

Common push technologies include:

- **WebSockets**: a persistent, two-way connection.
- **Server-Sent Events (SSE)**: a persistent, server-to-client event stream over HTTP.
- **Webhooks**: the server sends an HTTP request to another server when an event occurs.
- **Mobile push notifications**: a platform service delivers notifications to a device.
- **Message brokers**: services consume events from systems such as Kafka, RabbitMQ, or cloud queues.

```text
Client                 Server
  | ===== persistent connection ===== |
  |                                    |
  | <--------- event/update ----------- |
  | <--------- event/update ----------- |
```

### Example

In a chat application, when a new message arrives, the server pushes it to connected users. The browser does not need to ask every second whether a new message exists.

### Polling advantages

- Simple to implement with ordinary HTTP requests.
- Works well through many proxies, firewalls, and load balancers.
- The client controls request frequency.
- Easy to recover: the client can ask for the current state again.
- Often a good choice for low-frequency updates.

### Polling disadvantages

- Requests may be sent even when nothing has changed.
- Frequent polling wastes bandwidth, CPU, and battery.
- Updates may be delayed until the next poll.
- Many clients polling at the same time can create a traffic spike.

### Push advantages

- Low latency: updates can arrive immediately.
- Less unnecessary traffic when events are infrequent.
- Good for real-time user experiences.
- The server can notify clients as soon as an event occurs.

### Push disadvantages

- More connection and infrastructure complexity.
- Persistent connections consume server and network resources.
- Disconnections, reconnection, authentication, and message ordering must be handled.
- Some networks, proxies, or clients may not support every push technology well.
- The server must know where to send the event, or the receiving service must expose an endpoint.

---

## 3. Short Polling vs. Long Polling

Both are polling techniques. The difference is how long the server keeps each request open.

### Short polling

With short polling, the server responds immediately to every request.

```text
Client                 Server
  | ---- request ------> |
  | <--- current state -- |
  | wait for interval     |
  | ---- request ------> |
  | <--- current state -- |
```

For example, the client may call the server every five seconds:

```text
request -> response
wait 5 seconds
request -> response
wait 5 seconds
```

If nothing has changed, the server may return the same state or a response such as `204 No Content`.

#### Short polling is useful when

- Updates are not frequent.
- A small delay is acceptable.
- The implementation should be very simple.
- The client needs a regular heartbeat or periodic refresh.
- The number of clients is small or the polling interval is sufficiently large.

#### Short polling problems

If 100,000 clients poll every 5 seconds, the system receives approximately:

```text
100,000 / 5 = 20,000 requests per second
```

Most of those requests may return "nothing changed." This can be expensive.

---

### Long polling

With long polling, the client sends a request, but the server waits before responding if there is no new data.

```text
Client                 Server
  | ---- request ------> |
  |                      | wait for an event
  |                      | event occurs
  | <--- event/data ----- |
  | ---- new request ---> |
```

The server eventually responds for one of these reasons:

1. New data is available.
2. A timeout is reached.
3. An error occurs.

After receiving a response, the client usually opens another long-poll request.

### Example

The client asks for new notifications:

```text
GET /notifications?after=event-500
```

If a notification is available, the server returns it immediately. If not, the server waits, perhaps up to 30 seconds. The client then reconnects after receiving the response or after the timeout.

### Long polling advantages

- Lower latency than normal short polling.
- Fewer empty responses when events are infrequent.
- Can work with standard HTTP infrastructure.
- Often easier to deploy than WebSockets.

### Long polling disadvantages

- The server must manage many requests that remain open.
- Timeouts and reconnections add complexity.
- A proxy or load balancer may close an idle connection.
- It is still not a true permanent push connection.
- Under heavy traffic, many waiting connections can consume significant resources.

### Short polling vs. long polling

| Topic | Short polling | Long polling |
|---|---|---|
| Server response | Immediate | Waits when there is no new data |
| Update delay | Up to the polling interval | Usually close to the event time |
| Empty responses | Common | Less common |
| Implementation | Simplest | More complex |
| Connection lifetime | Very short | Can remain open for a while |
| Best for | Periodic refreshes | Near-real-time updates over HTTP |

---

## 4. When Should You Use Polling?

Use polling when the client can safely ask for the current state and a small delay is acceptable.

Good use cases include:

- Checking the status of a background job.
- Refreshing an admin dashboard every 30 seconds.
- Monitoring a batch process where updates are not urgent.
- Integrating with a third-party API that does not provide webhooks.
- Working in environments where persistent connections are difficult.
- Reading a resource whose state is more important than every individual event.

### Choose short polling when

- The update interval is predictable.
- The system has relatively few clients.
- A delay of a few seconds or minutes is acceptable.
- Simplicity is more valuable than instant updates.

### Choose long polling when

- The client needs updates sooner than a normal polling interval allows.
- Events are relatively rare.
- WebSockets or SSE are unavailable or difficult to deploy.
- Standard HTTP compatibility is important.

### Poll state or events?

Polling is often safer when the client needs the **latest state** rather than every event.

For example, if a server changes a job from `processing` to `completed`, the client usually only needs to know the current state. It does not need every intermediate state change.

When every event matters, make sure the API supports a cursor, sequence number, or offset:

```text
GET /events?after=event-100
```

This helps the client continue from the correct position after a failure.

---

## 5. When Should You Use Push?

Use push when the server knows exactly when an event happens and the client benefits from receiving it quickly.

Good use cases include:

- Chat messages.
- Multiplayer game events.
- Live delivery or ride tracking.
- Real-time alerts and monitoring.
- Collaborative editing.
- Stock or market data where low latency matters.
- Progress updates for a long-running operation.

### Choose WebSockets when

- Both client and server need to send messages.
- The application is interactive and real-time.
- Examples include chat, games, collaboration, and live control systems.

### Choose Server-Sent Events when

- Only the server needs to send updates.
- The client can use a normal HTTP connection.
- Examples include notifications, dashboards, logs, and job progress.

### Choose webhooks when

- One server needs to notify another server.
- The receiving system can expose a public HTTP endpoint.
- Examples include payment updates, repository events, and third-party integrations.

### Choose mobile push notifications when

- The user may not have the application open.
- The operating system should deliver the notification to a device.
- The event is important enough to notify the user outside the active application.

---

## 6. Practical Decision Guide

Ask these questions:

### Question 1: Must the caller wait for the final result?

- **Yes**: use a synchronous request-response flow.
- **No**: use an asynchronous job or message-based flow.

### Question 2: How quickly must an update arrive?

- Minutes or seconds are acceptable: short polling may be enough.
- A few seconds or less is important: consider long polling, SSE, or WebSockets.

### Question 3: Does the client need every event or only the latest state?

- Latest state only: polling is often simple and reliable.
- Every event: use push or a cursor/offset-based event API.

### Question 4: Who knows when the event happens?

- The client knows when to check: polling is natural.
- The server knows when the event happens: push is usually more efficient.

### Question 5: Does communication need to go in both directions?

- Server-to-client only: SSE may be enough.
- Client-to-server and server-to-client: WebSockets may be a better fit.
- Server-to-server notification: use a webhook or message broker.

### Question 6: How reliable must delivery be?

For important events, do not assume that a network connection is permanent. Design for:

- Reconnection.
- Retries with backoff.
- Idempotency, so duplicate messages are safe.
- Message IDs or sequence numbers.
- A way to fetch missed events or current state.
- Authentication and authorization after reconnecting.

---

## 7. Common Patterns

### Pattern A: Asynchronous job + short polling

Good for report generation, video processing, and data imports.

```text
1. POST /jobs
2. Receive job ID
3. GET /jobs/{id} every few seconds
4. Download the result when status is completed
```

### Pattern B: Asynchronous job + webhook

Good when a server needs to notify another server.

```text
1. Client starts a job and provides a callback URL
2. Server processes the job asynchronously
3. Server sends POST /callback when complete
4. Receiver verifies the event and fetches the result
```

### Pattern C: Live dashboard + Server-Sent Events

Good when the server continuously sends updates and the client does not need a two-way real-time channel.

```text
1. Client opens an SSE connection
2. Server sends events as metrics change
3. Client reconnects automatically after a disconnect
```

### Pattern D: Chat + WebSockets

Good when both sides send frequent messages.

```text
1. Client opens a WebSocket connection
2. Client sends a message
3. Server broadcasts it to other clients
4. Both sides can send events at any time
```

---

## 8. Summary Table

| Pattern | Who starts communication? | Waiting behavior | Typical latency | Common use cases |
|---|---|---|---|---|
| Synchronous request-response | Client | Caller waits for result | Immediate response flow | Login, reading data, creating a small resource |
| Asynchronous job | Client starts; result comes later | Caller does not wait | Depends on job and notification method | Reports, video processing, data pipelines |
| Short polling | Client repeatedly asks | Each request ends quickly | Poll interval | Periodic status checks |
| Long polling | Client asks; server may wait | Request remains open temporarily | Near real-time | Notifications over standard HTTP |
| Server-Sent Events | Server sends over an open HTTP stream | Persistent connection | Near real-time | Live dashboards, logs, notifications |
| WebSockets | Either side | Persistent two-way connection | Very low | Chat, games, collaboration |
| Webhook | Sending server calls receiving server | No client polling needed | Near real-time | Payment and third-party events |

## Final rule of thumb

Use **synchronous communication** when the caller needs the answer now and the work is short.

Use **asynchronous communication** when the work is slow, independent, or can be completed later.

Use **polling** when the client can ask for state, a delay is acceptable, or infrastructure simplicity is important.

Use **push** when the server knows when events happen and low latency or efficient delivery matters.

Start with short polling for simple, low-frequency status checks. Move to long polling, SSE, WebSockets, webhooks, or a message broker when traffic, latency, or real-time requirements justify the additional complexity.

---

## 9. What Layers Does an API Request Pass Through?

When an application calls an API, the request usually travels through several layers before the application code handles it. The exact setup varies by company and architecture, but this is a common path:

```text
Client
  -> DNS
  -> Internet / network
  -> CDN or edge service (optional)
  -> Load balancer (optional)
  -> Reverse proxy / API gateway (optional)
  -> Application web server
  -> Middleware
  -> Route handler / controller
  -> Business logic / service
  -> Database or another service (if needed)
  <- Response travels back through the layers
```

### Step 1: The client creates an HTTP request

The client chooses a URL, HTTP method, headers, and possibly a body. For example:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Authorization: Bearer <token>

{ "productId": "p-42", "quantity": 2 }
```

The method describes the intended operation (`GET`, `POST`, `PUT`, or `DELETE`). Headers carry metadata such as content type and credentials. A body commonly carries submitted data.

### Step 2: DNS finds the server's network address

The client asks the Domain Name System (DNS) for the IP address associated with `api.example.com`. DNS is like a directory that translates a human-readable domain name into a network address.

DNS does not normally process the API request itself. It helps the client find where to send it.

### Step 3: The request travels over the network

The client opens a network connection to the server or to an intermediary in front of it. With HTTPS, TLS encrypts the communication and verifies the server's identity. The request then travels across networks to its destination.

### Step 4: Edge services may handle the request

Some systems use a Content Delivery Network (CDN) or other edge service. It may:

- Return cached content without contacting the application.
- Block known malicious traffic.
- Apply rate limits or basic filtering.
- Forward requests that need dynamic processing to the origin system.

This layer is optional and is more common for public, high-traffic applications.

### Step 5: A load balancer selects an application instance

If the application runs on several servers, a load balancer chooses an available instance. It can spread traffic across instances and stop sending traffic to an unhealthy instance.

A load balancer may also terminate TLS or perform health checks. Its exact responsibilities depend on the deployment.

### Step 6: A reverse proxy or API gateway receives the request

A reverse proxy sits in front of application servers and forwards incoming requests to them. An API gateway is a specialized entry point that may also apply API-related policies, such as authentication, rate limits, routing, and request transformation.

These components are common, but not every system uses a separate one. Sometimes a load balancer, gateway, and reverse proxy are combined in one product.

### Step 7: The application server and middleware process it

The application server accepts the HTTP request and passes it through middleware. Middleware is shared code that runs around many routes. It may:

- Parse JSON and other request formats.
- Check authentication and permissions.
- Validate common headers.
- Add logging and tracing information.
- Apply application-level rate limits.
- Convert errors into consistent HTTP responses.

Middleware can reject a request before it reaches the route handler. For example, an invalid token may produce `401 Unauthorized`.

### Step 8: A route handler calls business logic

The router matches the method and path, such as `POST /orders`, to a route handler or controller. The handler reads the input, checks request-specific rules, and calls business logic.

Business logic implements the application's rules. For an order, it might check product availability, calculate the price, and decide whether the order can be created. Keeping these rules separate from network handling makes them easier to understand and test.

### Step 9: The application may access data or other services

The business logic may read or write a database, call another API, or send a message to a queue. These are additional network operations, each with their own latency and failure modes.

For example, creating an order may write the order to a database and publish an `OrderCreated` event. A slow dependency can make the API response slow, so production systems use timeouts and appropriate retry rules.

### Step 10: The response returns to the client

The application creates an HTTP response with a status code, headers, and usually a body. For example:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{ "orderId": "o-123", "status": "created" }
```

The response travels back through the network and any proxies or load balancers. The client reads it and updates the user interface or continues its own work.

### A useful mental model

The request moves **from the outside toward the application**. Each layer has a focused job: find the destination, protect or route traffic, process the HTTP request, apply business rules, and access data. The response then moves back toward the client.

Not every architecture has every layer, and the layer names are not always separate machines. A small application may go almost directly from a web server to application code. A large system may have multiple gateways, services, and data stores.

---

## 10. Forward Proxy vs. Reverse Proxy

A **proxy** is an intermediary that sends or receives network requests on behalf of another party. The key difference is whose side the proxy represents.

### Forward proxy

A forward proxy represents **clients**. The client sends its request to the proxy, and the proxy sends it onward to an internet server.

```text
Client -> Forward proxy -> Website / API
```

The destination server sees the proxy as the direct network connection (although other identifying information may sometimes be forwarded). The client may use the proxy to control or protect its outbound access.

Common uses include:

- A company controlling which websites employees can access.
- Filtering or logging outbound internet traffic.
- Routing traffic through an approved network path.
- Hiding client network addresses from destination servers in some setups.

### Reverse proxy

A reverse proxy represents **servers**. The client sends a request to the reverse proxy, and the proxy forwards it to one of the servers behind it.

```text
Client -> Reverse proxy -> Application server(s)
```

The client usually sees one public domain, such as `api.example.com`, and does not need to know which internal server handles the request.

Common uses include:

- Forwarding requests to the correct application or service.
- Distributing traffic across multiple application instances.
- Terminating HTTPS connections.
- Applying rate limits, access rules, or request filtering.
- Hiding internal server addresses and topology.
- Caching some responses.

### Side-by-side comparison

| Topic | Forward proxy | Reverse proxy |
|---|---|---|
| Represents | The client or client network | The server or server network |
| Typical direction | Client -> proxy -> internet server | Internet client -> proxy -> application server |
| Usually configured by | The client, organization, or network administrator | The service owner or platform team |
| Main purpose | Control or route outbound client traffic | Protect, route, or scale inbound server traffic |
| Example | Company web access proxy | Nginx, Envoy, or a cloud load balancer in front of an API |

### Easy way to remember

- **Forward proxy:** forward traffic from clients to destinations.
- **Reverse proxy:** receive traffic for servers and forward it to those servers.

The word “forward” or “reverse” describes the proxy's position from the perspective of the party it represents. It does not mean that one proxy type only supports one HTTP method or direction of response traffic.

### Example: visiting a website through each proxy

With a forward proxy, a company laptop is configured to send outbound web traffic through the company's proxy:

```text
Laptop -> Company forward proxy -> example.com
```

With a reverse proxy, the website owner places a proxy in front of its application:

```text
Browser -> api.example.com reverse proxy -> one of the API servers
```

### How a reverse proxy fits into the API request path

A reverse proxy is often one of the first server-side components to receive an API request. It can route `/users` to a user service and `/payments` to a payment service, or send requests to healthy instances of the same service. It is not necessarily the application itself: it typically forwards the request and may apply shared networking or security policies along the way.

---

# Backend Development

This chapter covers four backend topics that often come up when building reliable services:

1. Idempotency and HTTP methods
2. Microservices compared with a monolith
3. Circuit breakers
4. Container orchestration, Docker Compose, and Kubernetes

---

## 11. Idempotency

An operation is **idempotent** when repeating it has the same intended effect as doing it once.

For example, setting a user's city to “Hanoi” is idempotent:

```text
Set city to Hanoi
Set city to Hanoi again
```

After either one or many requests, the city is still “Hanoi.”

By contrast, “add one item to the cart” is not idempotent if every repeated request adds another item.

### Why idempotency matters

Networks fail in confusing ways. A client may send a request, the server may complete it, and then the response may get lost. The client cannot tell whether the server did the work, so it may retry.

Without idempotency, a retry might cause the action twice. This is especially serious for payments, orders, and other operations that create side effects.

### Which REST methods are idempotent?

HTTP defines the intended effect of common methods. “Idempotent” refers to the effect on server state; repeated responses do not have to be byte-for-byte identical. Logging each request or updating a “last accessed” timestamp does not usually change the intended effect of the method.

| Method | Idempotent? | Typical meaning |
|---|---|---|
| `GET` | Yes | Read a resource; should not make a requested state change |
| `HEAD` | Yes | Read the headers that a `GET` would return |
| `PUT` | Yes | Create or replace a resource at a known URL with the supplied representation |
| `DELETE` | Yes | Make the resource absent; repeating the request should leave it absent |
| `OPTIONS` | Yes | Ask which communication options are supported |
| `TRACE` | Yes by HTTP semantics | Diagnostic request that echoes information about the request path; often disabled for security reasons |
| `POST` | No, by default | Submit data or ask the server to perform an action; repeating may create another result |
| `PATCH` | Not guaranteed | Partially update a resource; whether repeating has the same effect depends on the patch operation |

The method name alone does not make an API safe. An API should honor the method's documented meaning. For example, a `GET` endpoint that charges a card is poorly designed because clients and intermediaries may retry or prefetch `GET` requests.

### `PUT` and `PATCH` example

Suppose a user resource is `/users/42`.

This `PUT` request sets the user's name to “Sam”:

```http
PUT /users/42
Content-Type: application/json

{ "name": "Sam" }
```

Sending the same request again still leaves the name as “Sam,” so the intended change is idempotent.

A `PATCH` that sets a value is also repeatable in effect:

```http
PATCH /users/42
Content-Type: application/json

{ "name": "Sam" }
```

But a patch operation such as “increase balance by $10” is not idempotent if repeated. `PATCH` itself does not promise idempotency; the specific operation matters.

### Making a `POST` operation safe to retry with an idempotency key

Sometimes the API needs `POST` to create something, such as a payment. The client can generate a unique **idempotency key** for one logical action and send it with the request:

```http
POST /payments
Idempotency-Key: order-781-payment-attempt-1
Content-Type: application/json

{ "orderId": "order-781", "amount": 25.00 }
```

The server stores the key and the result of the first request. If the client retries with the same key, the server returns the original result instead of creating another payment.

```text
First request with key K  -> create payment P; save K -> P
Retry with key K          -> return payment P; do not create another
New logical action, key L -> create a different payment
```

The server should also check that a repeated key is being used with the same operation and request data. Reusing one key for a different amount should be rejected, not silently treated as the original request.

### A practical situation: preventing duplicate payments

Imagine a user clicks “Pay” once. The payment provider charges the card, but the response times out before it reaches the browser. The browser retries.

1. The browser creates one idempotency key for that payment attempt.
2. It sends the key with the payment request.
3. The backend records the key and payment result together in durable storage.
4. A retry uses the same key.
5. The backend returns the saved result rather than charging again.

This is useful for payment creation, order submission, booking, and other operations where a network retry must not repeat a real-world action. A new user action should use a new key. Idempotency prevents duplicate effects; it does not by itself guarantee that the operation succeeds.

---

## 12. Microservices vs. a Monolith

A **monolith** is an application built and deployed as one main unit. Its features may be organized into separate modules, but they usually run together and share a release process.

With **microservices**, an application is split into smaller services. Each service owns a focused area, can often be deployed separately, and communicates with other services over a network.

### Simple example: an online store

A monolith might contain these modules in one application:

```text
Store application
  - users
  - catalog
  - orders
  - payments
  - shipping
```

A microservices version might run separate services:

```text
Web app -> User service
        -> Catalog service
        -> Order service -> Payment service
                        -> Shipping service
```

### Basic difficulties of microservices

#### 1. Network calls can fail

In a monolith, one module can call another in memory. In microservices, a service usually calls another over a network. The network can be slow, unavailable, or interrupted even when both services are healthy.

#### 2. A user action may depend on several services

Creating an order might require the order, payment, and inventory services. If one step succeeds and a later step fails, the system must decide how to recover. A single database transaction usually cannot cover every service.

#### 3. Data is spread across services

Each service may own its own database. A report that needs data from several services is harder to build, and updates may not become visible everywhere at the same moment.

#### 4. Debugging needs more context

A single request may pass through many services. Logs from only one service may not explain the full failure. Teams commonly need shared request IDs, centralized logs, metrics, and distributed tracing.

#### 5. Deployment and operations become more involved

Instead of deploying one application, teams manage many services, configurations, network rules, secrets, health checks, and versions. A change may require compatible updates across several services.

#### 6. More services do not automatically mean better scaling

Microservices let teams scale one busy service separately, but they also add network overhead and operational work. If the application and team are small, that complexity may cost more than it provides.

### Why choose a monolith?

A well-organized monolith is often a good starting point because it is simpler to build, test, run, and change. Modules can still have clear boundaries. If a particular area later needs independent deployment or scaling, it can be separated based on real needs.

### Why choose microservices?

Microservices may help when different parts of a large product need independent releases, different scaling levels, or clear ownership by separate teams. They work best when the organization can support the extra deployment and monitoring work.

**Rule of thumb:** choose architecture based on the product and team's current needs. Splitting code into services adds distributed-systems problems, so do it for a specific benefit rather than because “microservices” sounds more scalable.

---

## 13. Why Do Microservices Need a Circuit Breaker?

A **circuit breaker** is a component that stops sending requests to a dependency that is repeatedly failing. It gives that dependency time to recover and prevents callers from wasting resources waiting for requests that are unlikely to succeed.

### The problem it solves

Suppose the order service calls a payment service. The payment service becomes slow. Without protection:

1. Each order request waits a long time for payment.
2. More requests arrive while earlier ones are still waiting.
3. The order service runs out of threads or connections.
4. The order service also becomes unavailable, even if its own code is healthy.

This spread of failure is called a **cascading failure**.

### The three circuit breaker states

```text
Closed -- repeated failures --> Open -- wait period --> Half-open
  ^                                                    |
  +---------------- successful test requests ----------+
```

- **Closed:** requests flow normally. The breaker counts failures.
- **Open:** after a configured failure threshold, requests fail quickly or use a fallback instead of calling the struggling service.
- **Half-open:** after a wait period, the breaker allows a small number of test requests. If they succeed, it closes; if they fail, it opens again.

“Closed” means the path is open for requests; “open” means the breaker is blocking calls. This naming can feel backward at first.

### What a circuit breaker helps with

- Stops a slow dependency from tying up too many resources.
- Limits how quickly a failing dependency receives more requests.
- Gives a recovering service time to become healthy.
- Allows the caller to return a clear error or a safe fallback sooner.

### What it does not do

A circuit breaker does not repair the failed service and does not guarantee that an operation succeeds. It should be combined with sensible timeouts, limited retries, monitoring, and a clear fallback or error response.

Retries need special care: retrying every failed request immediately can add even more load to an already struggling service. Use bounded retries with delays, and retry only when the operation is safe to repeat.

### Example

If the recommendation service is unavailable, an online store might open the breaker and show the product page without recommendations. If the payment service is unavailable, silently pretending payment succeeded would be unsafe; the application should instead explain that payment could not be confirmed and provide a safe way to check or retry.

---

## 14. Container Orchestration: Docker Compose vs. Kubernetes

### First, what is a container?

A container packages an application with the files and libraries it needs to run. Docker can build and run containers, helping the application behave consistently across a developer's computer and a server.

Running one container is manageable by itself. Running many containers across several machines raises new questions:

- Which machine should run each container?
- What happens if a container crashes?
- How do we add or remove instances as traffic changes?
- How do containers find one another?
- How are secrets and configuration supplied?
- How do we release a new version without taking the whole application offline?

**Container orchestration** is software that helps answer these questions and keeps the desired application running.

### What Docker Compose is good at

Docker Compose describes and runs a group of containers, usually on one machine. For example, a developer can start an API, database, and cache together with one configuration.

Compose is useful for:

- Local development.
- Learning and small projects.
- Integration testing with several dependent containers.
- Running a simple application on one host when its limits are acceptable.

Compose can restart containers and manage their connections on that host. It is often the simplest choice for development and modest deployments.

### Why use Kubernetes?

Kubernetes is a container orchestration platform designed to manage workloads across a cluster of machines. It continuously compares the actual running system with the desired configuration and takes action to bring them closer together.

For example, if the configuration says “keep three API instances running” and one crashes, Kubernetes can start another instance. It can also provide:

- Scheduling containers onto available machines in a cluster.
- Restarting failed containers and replacing unhealthy instances.
- Scaling the number of instances.
- Service discovery and stable network names for changing instances.
- Rolling out a new version gradually and supporting rollback workflows.
- Configuration and secret distribution.
- Health checks and traffic routing to ready instances.

### Comparison

| Need | Docker Compose | Kubernetes |
|---|---|---|
| Typical scope | One machine | A cluster of machines |
| Local development | Excellent fit | Usually more than needed |
| Restart a failed container | Supported on the host | Supported, with cluster-level replacement and scheduling capabilities |
| Run several replicas across machines | Not its main purpose | A core use case |
| Scaling and service discovery | Basic and host-focused | Designed for larger, changing deployments |
| Operational complexity | Lower | Higher; requires platform knowledge and ongoing care |

### Why not use Kubernetes for everything?

Kubernetes is powerful, but it adds setup, configuration, monitoring, upgrades, and operational learning. For a small app on one server, Compose or a managed application platform may be easier and cheaper to operate.

Choose Kubernetes when the need to manage many services or replicas across machines justifies that extra work. The goal is not to use the most advanced tool; it is to run the application reliably with a level of operational complexity the team can manage.

### Simple analogy

Think of containers as packed lunch boxes:

- Docker builds and runs each lunch box.
- Docker Compose tells one kitchen how to prepare several lunch boxes together.
- Kubernetes coordinates many kitchens: it assigns work, replaces missing lunch boxes, and adjusts how many are prepared as demand changes.

The analogy is only a starting point: real orchestration also handles networking, health, configuration, and safe releases.
