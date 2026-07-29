# Submission Checklist

- Public GitHub repository
- Apache-2.0 license detected by GitHub
- CI passing on `main` (including the live-DataHub integration job)
- README quickstart works on a clean clone
- README shows the report screenshot and architecture diagram
- `examples/` contains generated report and write-back dry-run artifacts
- Demo video under 3 minutes ([script](demo-video-script.md)) — replace
  `[DEMO VIDEO LINK]` in the README once uploaded
- Devpost text description pasted from [devpost-description.md](devpost-description.md)
- DataHub live demo path verified with Docker
- Devpost submission links to the repository and demo video
- Optional bonus: file [the upstream SDK issue](upstream-scroll-404-issue.md)
  and link it in the submission

Before submitting:

```bash
make test
make examples
make demo
```
