# Vendor face compatibility — E08
Status: source discovery only; no vendor model certified.

Sources:
- https://gilbertengineeringusa.com/pages/xlights-models — official downloads; singing tree 190, 217, 340, 500 pixel variants.
- https://hohenseefamily.com/xlights/Models/ — third-party archive, Boscoyo trees, pumpkins, Santa, skulls, high-resolution characters. Prefer original vendor download; verify provenance and redistribution rights.
- https://manual.xlights.org/xlights/chapters/chapter-four-sequencer/singing-faces — Single Nodes, Node Ranges, Matrix definitions.

## Acceptance checklist
- [ ] Acquire original Boscoyo models via vendor or native xLights model picker.
- [ ] Acquire official Gilbert Engineering models.
- [ ] Acquire HolidayCoro, EFL and LOR representative models.
- [ ] Record exact source URL, SHA256, license, model name, face name, type and mouth keys; do not commit third-party geometry without permission.
- [ ] Test actual Single Nodes and Node Ranges separately; Matrix image definitions require separate handling.
- [ ] Validate 2/3/5/10 mouth cases, aliases, missing REST, closed consonants, silence, and independent singers.
- [ ] Check native xLights decoded frames against original node assignments.
- [ ] Render same cleared audio before/after, 3 seconds then 30 seconds then full only after approval.
- [ ] Preserve harmony admission safeguards; no merge or release without approval.

Synthetic tests in PR287 are not evidence of manufacturer compatibility.

## Compatibility and permission policy (owner direction, 2026-11-30)
- Production routing is manufacturer-neutral: discover standard native face definitions and capabilities at runtime from user-supplied layouts. Do not hardcode proprietary geometry, node maps, brand identifiers or artwork.
- Distributed tests and initial demonstration videos use independently authored synthetic models and cleared audio. Do not copy vendor designs into synthetic fixtures.
- Private compatibility testing of lawfully acquired models is subject to applicable terms; no assumption that download permits redistribution, public video or commercial use. Keep restricted assets outside the repository and public artifacts; retain required notices.
- Do not remove attribution or rename copied assets to evade license obligations.
- Owner intends to seek individual vendor permissions after independent lead/harmony/background vocal accuracy is demonstrated in a working video. Prepare a vendor-neutral proof first, with synchronized audio and native before/after footage, including overlap, exclusive singing and silence.
- Do not contact vendors on the owner's behalf or publish vendor-specific footage without authorization and appropriate permissions.
- Separate functional compatibility, license clearance and owner visual approval in the ledger. No claim of endorsement.
