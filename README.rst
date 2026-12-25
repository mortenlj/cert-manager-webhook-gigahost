Gigahost webhook
================

A cert-manager ACME dns-01 webhook for the Gigahost DNS API.
It solves dns-01 challenges by creating and deleting TXT records through ``https://api.gigahost.no/api/v0`` using a Bearer API key.
The solver name is ``gigahost``, and the aggregated API group is ``acme-gigahost.ibidem.no`` (APIService ``v1alpha1.acme-gigahost.ibidem.no``).
Only dns-01 challenges are supported.

Prerequisites
-------------

* cert-manager installed in the cluster, with its controller ServiceAccount named ``cert-manager`` in the ``cert-manager`` namespace.
* A Gigahost API key (``flux_live_...``) used as a Bearer token for the Gigahost API.
* A SealedSecret that creates the API-key Secret in the ``cert-manager`` namespace.

The Helm chart does not create the API-key Secret.
Create the plain Secret below, seal it with ``kubeseal``, and apply the sealed manifest to the cluster.

.. code-block:: yaml

   apiVersion: v1
   kind: Secret
   metadata:
     name: gigahost-webhook-api-key
     namespace: cert-manager
   type: Opaque
   stringData:
     apiKey: flux_live_...

.. code-block:: console

   kubeseal --format yaml < gigahost-webhook-api-key.yaml > gigahost-webhook-api-key-sealed.yaml
   kubectl apply -f gigahost-webhook-api-key-sealed.yaml

The webhook Deployment reads ``apiKey`` from this Secret and fails fast at startup when it is missing, so the pod crash-loops until the SealedSecret has been unsealed.
The Secret name and key are configurable through the chart's ``apiKeySecret`` values.

Deployment
----------

Pushing to ``main`` runs CI.
CI builds ``ghcr.io/mortenlj/cert-manager-webhook-gigahost``, renders the chart via ``mise run manifests`` into ``mise-output/deploy.yaml``, and applies that manifest to ``k3s.home.ibidem.no``.

The Helm chart at ``charts/gigahost-webhook`` deploys into the ``cert-manager`` namespace.
It creates a Service on port 443 targeting container port 3000, a self-signed Issuer ``gigahost-webhook-selfsigned``, and a Certificate ``gigahost-webhook-tls`` for ``gigahost-webhook.cert-manager.svc`` and ``gigahost-webhook.cert-manager.svc.cluster.local``.
It also creates the APIService annotated with ``cert-manager.io/inject-ca-from: cert-manager/gigahost-webhook-tls``, plus a ClusterRole and ClusterRoleBinding granting the cert-manager ServiceAccount create access to ``challengepayloads`` in the ``acme-gigahost.ibidem.no`` group.
cert-manager's ca-injector populates the APIService CA bundle from the Certificate.

The chart's overridable values are ``groupName``, ``image``, ``apiKeySecret``, ``certificate.secretName``, ``certManager.serviceAccountName``, ``certManager.namespace``, and ``replicaCount``.
See ``charts/gigahost-webhook/values.yaml`` for defaults.

To check the chart and rendered manifests locally without deploying, run:

.. code-block:: console

   helm lint charts/gigahost-webhook
   mise run manifests

``mise run manifests`` renders with the local ``ttl.sh/mortenlj-cert-manager-webhook-gigahost`` image and version fallback ``1h`` unless an image name argument or ``MORTENLJ_MISE_LIB_CLEAN_VERSION`` is provided.

Configuring an Issuer
---------------------

Configure a cert-manager Issuer (or ClusterIssuer) with a ``dns01.webhook`` solver pointing at the webhook group and solver name.
Leave ``config`` empty, because the API key is supplied ambiently through ``GIGAHOST_API_KEY`` on the webhook Deployment and is never configured on the Issuer.

.. code-block:: yaml

   apiVersion: cert-manager.io/v1
   kind: Issuer
   metadata:
     name: gigahost
     namespace: default
   spec:
     acme:
       email: admin@example.no
       privateKeySecretRef:
         name: gigahost-account-key
       server: https://acme-v02.api.letsencrypt.org/directory
       solvers:
         - dns01:
             webhook:
               groupName: acme-gigahost.ibidem.no
               solverName: gigahost
               config: {}

Issue a Certificate with that Issuer.

.. code-block:: yaml

   apiVersion: cert-manager.io/v1
   kind: Certificate
   metadata:
     name: example-no
     namespace: default
   spec:
     secretName: example-no-tls
     dnsNames:
       - example.no
       - www.example.no
     issuerRef:
       name: gigahost
       kind: Issuer

Local development
-----------------

Install ``mise`` and ``uv`` (Python 3.14), then run the checks:

.. code-block:: console

   mise run test
   mise run lint
   mise run fmt
   mise run fmt-check
   mise run ci

``mise run ci`` runs the Python tests, Ruff lint and format checks, ``helm lint charts/gigahost-webhook``, and a manifest render.

Run the server directly with the required environment variables:

.. code-block:: console

   GROUP_NAME=acme-gigahost.ibidem.no GIGAHOST_API_KEY=flux_live_... mise run local

``GROUP_NAME`` and ``GIGAHOST_API_KEY`` are required at startup.
Optional settings are ``MODE`` (``Debug`` or ``Release``), ``BIND_ADDRESS``, ``PORT``, ``TLS_CERT_FILE``, and ``TLS_PRIVATE_KEY_FILE``.
By default the server listens on ``127.0.0.1:3000`` over HTTP, with probes at ``/healthz``, ``/readyz``, and ``/livez``.
``test_main.http`` contains HTTP client samples for discovery, probes, and Present/CleanUp challenge payloads; set ``base_url`` to your local server address before running them.
