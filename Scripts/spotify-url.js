var url = ($request && $request.url) || "";
var nextUrl = url;

if (nextUrl.indexOf("com:443") !== -1) {
  nextUrl = nextUrl.replace(/com:443/g, "com");
}
if (nextUrl.indexOf("platform=iphone") !== -1) {
  nextUrl = nextUrl.replace(/platform=iphone/g, "platform=ipad");
}

if (nextUrl !== url) {
  $done({ url: nextUrl });
} else {
  $done({});
}
