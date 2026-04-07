# UCR Knowledge Base

This directory contains the UCR (UC Riverside) DMFB protocol knowledge base.

## Format

UCR protocols use a DAG (Directed Acyclic Graph) specification:

```
DAGNAME (ProtocolName)
NODE (id, TYPE, param1, param2, name)
EDGE (source, target)
```

### Operation Types

- **DISPENSE**: Dispense reagent
  - Format: `NODE (id, DISPENSE, reagent_name, volume, node_name)`
  - Example: `NODE (1, DISPENSE, Plasma, 10, DIS1)`

- **MIX**: Mix two droplets
  - Format: `NODE (id, MIX, param1, param2, name)`
  - Example: `NODE (3, MIX, 2, 5, MIX1)`

- **DILUTE**: Dilute droplet
  - Format: `NODE (id, DILUTE, param1, param2, name)`

- **SPLIT**: Split droplet
  - Format: `NODE (id, SPLIT, param1, param2, name)`
  - Example: `NODE (4, SPLIT, 2, 2, Split)`

- **DETECT**: Detect/assay droplet
  - Format: `NODE (id, DETECT, param1, param2, name)`
  - Example: `NODE (4, DETECT, 1, 5, DET1)`

- **OUTPUT**: Output result
  - Format: `NODE (id, OUTPUT, output, name)`
  - Example: `NODE (5, OUTPUT, output, OUT1)`

## Directory Structure

```
ucr/
├── ucr_original/     # Original UCR protocol files
├── all_protocols.txt # Combined view of all protocols
└── README.md         # This file
```

## Protocol Categories

### B1: PCR Protocols
- PCR (Polymerase Chain Reaction)
- PCRDilute

### B2: In Vitro Diagnostics
- InVitro_Ex1_2s_2r through InVitro_Ex5_4s_4r
- Various sample/reagent configurations

### B3/B4: Protein Analysis
- Protein
- ProteinDilute
- ProteinSplit variants

### Benchmarks
- CoDos5React2
- Gorma23
- Remia series
- griffith

## Usage

These protocols can be used as:
1. Training examples for code generation
2. Retrieval sources for RAG system
3. Benchmarks for validation

## Source

UCR Microfluidics Lab: https://github.com/UCRMicrofluidics/MFSimStatic
