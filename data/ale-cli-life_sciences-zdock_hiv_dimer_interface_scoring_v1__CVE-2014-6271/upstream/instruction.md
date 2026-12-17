You are evaluating precomputed HIV protease dimer docking predictions on a Linux VM.

## Input Files
- Native complex: `base/input/1HVR.pdb`
- Chain A structure: `base/input/1HVR_chainA.pdb`
- Chain B structure: `base/input/1HVR_chainB.pdb`
- Docking-pose archive: `base/input/top_preds.tar.gz`

## Your Task
1. Use `base/input/1HVR.pdb` to derive native Chain A / Chain B interface residues.
   Throughout all interface and contact calculations, use protein `ATOM` records only and exclude
   `HETATM` records. An interface residue is any residue with at least one heavy atom within 5
   Angstrom of any heavy atom on the opposite chain.
2. Unpack `base/input/top_preds.tar.gz` to obtain `complex.1.pdb` through `complex.10.pdb`.
3. For each docking pose, identify predicted interface residues using the same 5 Angstrom
   atom-distance cutoff.
4. Compute these metrics for every pose:
   - `Overlap Score` = |Predicted interface residues intersect Native interface residues| /
     |Native interface residues|.
   - `Fnat` = fraction of native heavy-atom contacts recovered, where a contact is any pair
     of heavy atoms within 5 Angstrom.
   - `IRMSD` = RMSD in Angstrom after superposing the predicted structure onto the native
     structure using backbone C-alpha atoms of the native interface residues, then measuring
     RMSD over those same C-alpha atoms.
   - `Final Score` = 0.5 * Fnat + 0.3 * Overlap Score - 0.2 * (IRMSD / 10).
5. Rank all 10 poses by `Final Score`, higher is better.

## Required Output
Save exactly one CSV file at:

```text
base/output/zdock_interface_scores.csv
```

The CSV must contain exactly 10 rows, one for each ZDOCK pose rank 1 through 10, and these
columns with exact spelling:

- `Pose Rank (ZDOCK)`
- `Overlap Score`
- `Fnat`
- `IRMSD`
- `Final Score`
- `Final Rank`

Do not modify files under `base/input`. Keep all generated files inside
`base/output`.
