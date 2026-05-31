{{/* Common labels applied to every resource. */}}
{{- define "modelguard.labels" -}}
app.kubernetes.io/part-of: modelguard
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{/* Postgres connection string shared by gateway and scanner. */}}
{{- define "modelguard.databaseUrl" -}}
postgresql://{{ .Values.postgres.user }}:{{ .Values.postgres.password }}@modelguard-postgres:5432/{{ .Values.postgres.db }}
{{- end -}}
