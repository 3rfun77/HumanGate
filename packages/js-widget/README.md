# HumanGate JS Widget

Embeddable browser widget.

## HTML

```html
<script src="https://captcha.example.com/widget.js" async defer></script>

<div
  class="humangate-widget"
  data-site-key="PUBLIC_SITE_KEY"
  data-action="signup"
  data-token-field="captcha_token"
  data-theme="light">
</div>
```

The widget injects a hidden input named by `data-token-field`. If omitted, the
field name is `humangate_token`.

## JavaScript

```js
HumanGate.render("#captcha", {
  siteKey: "PUBLIC_SITE_KEY",
  action: "signup",
  theme: "light",
  tokenField: "captcha_token",
  callback: function (token) {
    console.log(token);
  },
});
```

## Web Component

```html
<humangate-captcha
  site-key="PUBLIC_SITE_KEY"
  action="signup"
  token-field="captcha_token"
  theme="light">
</humangate-captcha>
```

## API Base URL

When loaded from `/widget.js`, the widget infers the CAPTCHA API origin from the
script URL. To override it:

```html
<div
  class="humangate-widget"
  data-site-key="PUBLIC_SITE_KEY"
  data-action="signup"
  data-api-base-url="https://captcha.example.com">
</div>
```

## Events

After a successful solve, the widget dispatches `humangate:verified` on the
widget element:

```js
document.querySelector("#captcha").addEventListener("humangate:verified", (event) => {
  console.log(event.detail.token);
});
```
