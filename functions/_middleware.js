// Hides build scripts, notes and config that live next to the site files.
// _routes.json sends only those paths here, so normal pages never run this function.
export async function onRequest({ request, env }) {
  const notFound = await env.ASSETS.fetch(new URL("/404.html", request.url));
  return new Response(notFound.body, {
    status: 404,
    headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" },
  });
}
