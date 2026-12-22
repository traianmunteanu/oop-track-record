# Oop track record: witness log

This repository holds the hashes of every prediction run Oop publishes, and proof of
when each one existed. It holds no predictions: only SHA-256 digests and timestamp
tokens. The predictions themselves are shown on the site, and their exact text (the
canonical form each digest is computed over) is published there from launch.

## Files

- `seals.tsv`: one line per prediction run, in commit order: sequence number, run id,
  model, the time the run was made (UTC), its digest and the previous run's digest.
  `digest = sha256(previous digest || canonical text of the run)` (`sha256-v1`), so each
  line commits to every line before it.
- `tsa/<seq>.tsr`: an RFC 3161 timestamp token from [FreeTSA](https://freetsa.org) for
  the digest of seal `<seq>`. It proves that digest, and so every earlier one, existed
  at the time FreeTSA signed. A prediction counts in the track record only if a token
  at or after its run was signed before the game's tip-off.
- `days.tsv`: one summary digest per UTC day, `sha256(previous day || that day's run
  digests in order)`. The first line covers everything up to 17 Dec 2026.
- `next_tipoffs.tsv`: the first tip-off (UTC) of each of the next clusters of NBA games,
  from the public schedule. It isn't part of the record: a check in `.github/` uses it to
  notice when games are about to start and no new seal has arrived.

Runs from 6 Nov to 18 Dec 2026 were made before this log existed. They are in the chain,
but nobody outside saw them at the time; the first token (18 Dec 2026) fixes them from
then on, and the site marks them as not witnessed when made.

## Every model stays visible

Every model that appears in `seals.tsv` is shown on the site with its full record, from
its first seal to its last, including models that are later replaced or retired. A
model is never removed to hide a bad run of results. The check below lists the models
the site must show.

## Checking it yourself

```bash
# FreeTSA's certificates
curl -sO https://freetsa.org/files/cacert.pem
curl -sO https://freetsa.org/files/tsa.crt

# a token matches its seal's digest, and when it was signed
seq=71
digest=$(awk -F'\t' -v s=$seq '$1==s{print $5}' seals.tsv)
openssl ts -verify -digest "$digest" -in tsa/$seq.tsr -CAfile cacert.pem -untrusted tsa.crt
openssl ts -reply -in tsa/$seq.tsr -text | grep 'Time stamp'

# every line links to the one before
awk -F'\t' 'NR>2 && $6!=prev{print "broken at", $1} {prev=$5}' seals.tsv

# every model the site must show
tail -n +2 seals.tsv | cut -f3 | sort -u
```

Lines are only ever appended. A rewritten history would no longer match tokens
already signed, or copies others have made.
