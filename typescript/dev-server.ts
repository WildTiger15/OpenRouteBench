/**
 * Run the demo on your own machine, without a Vercel account:
 *   npm run dev     then open http://localhost:3000
 *
 * It serves public/index.html and sends /api/ask to the exact same function
 * that Vercel runs in production, so what you see here is what you deploy.
 */

import { readFile } from "node:fs/promises";
import { createServer } from "node:http";

import askFunction from "./api/ask.js";

const PORT = Number(process.env.PORT ?? 3000);
const PAGE = new URL("./public/index.html", import.meta.url);

const server = createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", `http://localhost:${PORT}`);

  if (url.pathname === "/api/ask") {
    // Turn Node's request into a standard web Request, like Vercel does.
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk as Buffer);
    const request = new Request(url, {
      method: req.method,
      headers: { ...(req.headers as Record<string, string>), "x-real-ip": req.socket.remoteAddress ?? "local" },
      body: req.method === "POST" ? Buffer.concat(chunks) : undefined,
    });
    const response = await askFunction.fetch(request);
    res.writeHead(response.status, Object.fromEntries(response.headers));
    res.end(await response.text());
    return;
  }

  if (url.pathname === "/" || url.pathname === "/index.html") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(await readFile(PAGE));
    return;
  }

  res.writeHead(404).end("Not found");
});

server.listen(PORT, () => console.log(`Demo running at http://localhost:${PORT}`));
