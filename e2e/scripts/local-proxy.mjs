// Only for running the tests inside the Playwright Docker image on the compose network:
// the app expects to be reached at localhost:3000 / :8000 / :8025, so forward those to the services.
// Not needed in CI or when Playwright runs on the same machine as `docker compose up`.
import net from "node:net";

const routes = { 3000: ["web", 3000], 8000: ["api", 8000], 8025: ["mailpit", 8025] };
for (const [localPort, [host, port]] of Object.entries(routes)) {
  net.createServer(client => {
    const upstream = net.connect(port, host);
    client.pipe(upstream).pipe(client);
    const close = () => { client.destroy(); upstream.destroy(); };
    client.on("error", close); upstream.on("error", close);
  }).listen(Number(localPort), "127.0.0.1", () => console.log(`proxy localhost:${localPort} -> ${host}:${port}`));
}
