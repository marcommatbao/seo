# M4 baseline preparation

Implemented an offline, standard-library-only snapshot builder and validator in
`backend/app/services/m4_baseline.py`. Importing it does not load app startup,
providers, database code or credentials. No API or migration is required.

The private artifact is `/tmp/genseo-m4-baseline.json`; its private hash manifest
is `/tmp/genseo-m4-baseline-manifest.json`. Both were created exclusively with
mode `0600`. Existing artifacts cannot be overwritten by the builder. The
manifest pins artifact bytes and source hashes; this is an integrity check,
not filesystem WORM storage. Preserve both files and the original source files
in controlled private storage before `/tmp` cleanup if durable retention is needed.
No durable copy was made in this slice.

The artifact contains only the workspace 2 / matbao.net observation cohort.
Public question text is retained; response snippets, article body, base64,
chat data and internal CDP row text are excluded. Article identity and current
body SHA-256 are distinct from the historical initial-import hash. Internal
aggregate measurement counts exist only in the private artifact.

Source scan dates retain their original strings. Offset-free timestamps have
ambiguous timezone; creation time uses UTC. Unknown model, location, language,
coverage and measurement values remain unknown. Each dimension records positive,
known and unknown counts plus numerator and known-value denominator. CDP status,
budget diagnostic, period, watermark and cap metadata are retained without
converting failures or missing values to zero. The requested GSC period is not
claimed as actual observed coverage.

## Reproduction

Run from the repository root. The build command intentionally fails if the
artifact already exists; use a new private filename to reproduce independently.

```sh
python3 backend/app/services/m4_baseline.py build /tmp/genseo-m4-baseline.json \
  --geo /tmp/genseo-evaluation-50-readback.json \
  --draft /tmp/m3-current-user-article.json \
  --initial /tmp/genseo-m3-draft-import.json \
  --evidence /tmp/cdp-evidence-matbaonet
python3 backend/app/services/m4_baseline.py validate /tmp/genseo-m4-baseline.json \
  --manifest /tmp/genseo-m4-baseline-manifest.json
python3 -m unittest discover -s backend/tests -p test_m4_baseline.py -v
```

For a source-only hash export, redirect the `manifest` action into a private
file, never into tracked documentation:

```sh
(umask 077; python3 backend/app/services/m4_baseline.py manifest \
  /tmp/genseo-m4-baseline.json > /tmp/genseo-m4-source-manifest.json)
```

## Verification and limits

Nine synthetic-fixture tests passed. They cover workspace isolation, duplicate
prompt/platform rejection, changed sources, altered totals and metadata,
unknown values, historical hash separation, unpublished draft checks,
private exclusive file creation and comparison rejection. The real private
artifact passed source reconstruction validation and permission/cohort checks.

The draft remains unpublished. Intervention date, post window and uplift are
unset. The comparison function fails closed: this first slice cannot establish
a before/after comparison, including cases with unknown coverage or model drift.
It does not implement a future causal measurement protocol.

## Main actions remaining

No live GET was performed: this preparation used the supplied saved draft
readback and made no network requests. Main may perform the separately scoped
limited draft readback and decide private durable retention. A changed source
requires a newly named snapshot and manifest; do not replace the pinned baseline.
Actual GSC coverage and a documented intervention/post window must be established
before any future comparison. No paid query, publish, deploy or commit occurred.


## Main completed readback and private retention

Main kiểm tra Article hiện hành sau sửa, tạo baseline revision mới trong /home/coder/.local/share/genseo-private/m4-20261210/ thay vì ghi đè baseline /tmp ban đầu. Nguồn cần tái hiện được sao chép cùng vùng riêng; thư mục0700, file0600; nằm ngoài repo/Git. Đây là lưu workspace riêng tư, không tuyên bố backup offsite. Currentbodyhash khớp live correctedreadback; statusdraft. Baselinechỉworkspace2,30câu/60observations từ report cósẵn. CLI validate --manifest pass; main9tests pass. Không queryBigQuery/GEO/AI mới, intervention/postwindow/uplift vẫnnull, comparechưatriểnkhai đoảnhhưởng thật. Import module bằngfilepath tránh app.services.__init__ nạp provider; CLIstandalone chuẩn dùngkhôngkhởiđộngapp.
