Gigahost webhook
=================

A cert-manager ACME DNS01 webhook for Gigahost.

The webhook requires the `GROUP_NAME` environment variable. 

To run it locally, use `GROUP_NAME=acme-gigahost.ibidem.no mise run local`. 

To test, use `mise run test`. 

Kubernetes APIService/RBAC/TLS wiring is not implemented yet.
