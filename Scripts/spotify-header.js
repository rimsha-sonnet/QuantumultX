var headers = ($request && $request.headers) || {};
var changed = false;

Object.keys(headers).forEach(function (name) {
  if (name.toLowerCase() === "if-none-match") {
    delete headers[name];
    changed = true;
  }
});

if (changed) {
  $done({ headers: headers });
} else {
  $done({});
}
