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
