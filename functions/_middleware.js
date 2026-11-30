// One address for the site: www.dailydesk.win.
// The bare domain and the *.pages.dev address redirect here permanently.
const HOME = "www.dailydesk.win";
export async function onRequest(context) {
  const url = new URL(context.request.url);
  const host = url.hostname;
  if (host === "dailydesk.win" || host.endsWith(".pages.dev")) {
    url.protocol = "https:"; url.hostname = HOME; url.port = "";
    return Response.redirect(url.toString(), 301);
  }
  return context.next();
}
