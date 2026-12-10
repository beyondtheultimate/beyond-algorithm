# Beyond Algorithm (frontend demo)
Open index.html. /login, /signup and /forgot-password redirect to hash routes when hosted.
## Demo authentication is NOT secure
demo-auth.js keeps accounts in localStorage with salted PBKDF2 password hashes. Anyone with the browser can edit roles and data, and route guards run only in the page.
Replace AUTH, data() and put() with a real service, make calls async, and enforce roles on the server before production.
