function deskHostRedirect(request, deskHost) {
  const headers = {'cache-control': {value: 'no-store'}, 'referrer-policy': {value: 'no-referrer'}};
  if (!/^[a-z0-9]+\.cloudfront\.net$/i.test(request.headers.host.value) ||
      (request.method !== 'GET' && request.method !== 'HEAD')) return {statusCode: 403, headers: headers};
  const origin = 'https://' + deskHost;
  // An OAuth flow started on the old host has no flow cookie on the new host.
  let destination = origin + '/auth/login';
  if (request.uri.indexOf('/auth/') !== 0) {
    const query = request.querystring || {};
    const pairs = [];
    Object.keys(query).forEach(name => {
      const field = query[name];
      (field.multiValue || [field]).forEach(entry => pairs.push(name + '=' + entry.value));
    });
    destination = origin + request.uri + (pairs.length ? '?' + pairs.join('&') : '');
  }
  headers.location = {value: destination};
  return {statusCode: 302, headers: headers};
}
