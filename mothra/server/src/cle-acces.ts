// The access key of the real dataset (masking-optional D5): one key per start, kept in memory, shown on the terminal only (never on the
// standard output, which a step file copies into a log that sessions read), asked of every route but the bundle's, which holds no data.
import { createHash, randomBytes, timingSafeEqual } from "node:crypto";
import { closeSync, openSync, writeSync } from "node:fs";

import type { FastifyInstance } from "fastify";

export const ACCESS_KEY_HEADER = "x-mothra-key";
const TERMINAL_PATH = "/dev/tty";

export function createAccessKey(): string {
  return randomBytes(32).toString("base64url");
}

// Constant time: the digests have one length whatever was received.
export function accessKeyMatches(expected: string, received: unknown): boolean {
  if (typeof received !== "string") return false;
  const digest = (value: string): Buffer => createHash("sha256").update(value).digest();
  return timingSafeEqual(digest(expected), digest(received));
}

export function accessKeyMessage(port: number, key: string): string {
  return `Mothra : http://127.0.0.1:${port}/#key=${key}\nNe collez pas cette adresse dans une session.\n`;
}

// Throws when the process has no terminal.
export function writeToTerminal(text: string): void {
  const terminal = openSync(TERMINAL_PATH, "w");
  try {
    writeSync(terminal, text);
  } finally {
    closeSync(terminal);
  }
}

// Decided on the route the router found (its pattern), never on the raw address: an encoded form reaches the same route. A request that
// matches no route reads nothing and is left to the not-found handler. Added before the routes, so that it applies to them.
export function guardWithAccessKey(app: FastifyInstance, key: string, bundleRoutes: readonly string[]): void {
  app.addHook("onRequest", async (request, reply) => {
    const pattern = request.routeOptions.url;
    if (request.is404 || pattern === undefined || bundleRoutes.includes(`${request.method} ${pattern}`)) return undefined;
    if (accessKeyMatches(key, request.headers[ACCESS_KEY_HEADER])) return undefined;
    request.log.error({ code: "ACCESS_KEY_REQUIRED" }, "request refused");
    // A text payload: the response schemas of the routes declare no 401.
    return reply.code(401).type("application/json; charset=utf-8").send(JSON.stringify({ error: "ACCESS_KEY_REQUIRED" }));
  });
}
