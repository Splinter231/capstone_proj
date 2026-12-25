# Architecture views

| View | Source | Shows |
| --- | --- | --- |
| System context (C4 level 1) | `context.dot` | People, system boundary, external systems |
| Containers and deployment (C4 level 2) | `container.dot` | Processes, files, trust boundary of the user's computer |
| Components (C4 level 3) | `component.dot` | Modules of the web application and of the offline tools |
| Core scenario | `sequence.mmd` | Order of calls for one upload, including the error path |
| Data model | `data.dot` | Tables planned for PB-12 |

Dashed boxes and lines are planned and not implemented yet. The images are made with `dot -Tpng -Gdpi=200 NAME.dot -o NAME.png` and, for the sequence, with Mermaid.
