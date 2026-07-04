# HumanGate Flask Plugin

Planned Flask integration:

- route decorator
- form helper
- manual verification client

Implemented now:

- `@captcha_required(action="contact_form")`

The decorator reads the response token from form, JSON, or `X-HumanGate-Token`,
verifies it through the HumanGate REST API, and stores the result on
`flask.g.humangate`.
