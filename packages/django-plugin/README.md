# HumanGate Django Plugin

Planned Django integration:

- `@captcha_required(action="login")`
- `CaptchaRequiredMixin`
- `HumanGateField(action="contact_form")`
- `{% humangate_widget action="login" %}`
- `python manage.py humangate_sync_actions`
- `python manage.py humangate_create_action vendor_apply --template signup`

Implemented now:

- `@captcha_required(action="login")`

The decorator reads the response token from `request.POST["humangate_token"]` or
the `X-HumanGate-Token` header, verifies it through the HumanGate REST API, and
stores the result on `request.humangate`.
