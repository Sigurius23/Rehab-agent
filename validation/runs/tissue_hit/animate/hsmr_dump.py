"""HSMR's demo (exp/run_demo.py) without drawing its overlay video: same detector, same recovery, same per-frame dump
(HSMR-<video>.npy, read by pipeline/adapters/hsmr_to_skelseq.py), checked identical (max difference 0 in every field,
710-frame clip, 2026-12-07). Saves the overlay's 4.5 minutes of ~14 for that clip; ViTDet person detection (~0.7 s
per frame on this GPU) is the rest. Run inside the HSMR checkout with its environment:

    cd upstream/IsshikiHugh/HSMR && python /path/to/hsmr_dump.py --input_path clip.mp4 --output_path out/ --max_instances 1

`full_cam_t` is computed as in HSMR's `visualize_full_img` (focal 5000 px on the full image, principal point at the
centre), the only part of the drawing step the dump needs.
"""
from lib.kits.hsmr_demo import *  # noqa: F401,F403  (HSMR's own demo namespace: parse_args, load_inputs, ...)


def full_cam_t_of(pd_cam_t, raw_imgs, det_meta):
    bbx_cs, n_per = det_meta['bbx_cs'], det_meta['n_patch_per_img']
    out, pp = [], 0
    for i in range(len(raw_imgs)):
        raw_h, raw_w = raw_imgs[i].shape[:2]
        s, e = pp, pp + n_per[i]
        t = pd_cam_t[s:e].clone().float()
        bs = to_tensor(bbx_cs[s:e, 2], device=t.device)
        bx = to_tensor(bbx_cs[s:e, 0], device=t.device)
        by = to_tensor(bbx_cs[s:e, 1], device=t.device)
        t[:, 2] = pd_cam_t[s:e, 2] * 256 / bs
        t[:, 1] += (by - raw_h / 2) / 5000 * t[:, 2]
        t[:, 0] += (bx - raw_w / 2) / 5000 * t[:, 2]
        out.append(t)
        pp = e
    return torch.cat(out, dim=0).numpy()


def main():
    args = parse_args()
    root = Path(args.output_path)
    root.mkdir(parents=True, exist_ok=True)
    raw_imgs, meta = load_inputs(args)
    if meta['type'] != 'video':
        raise SystemExit('hsmr_dump.py takes a video')
    detector = build_detector(batch_size=args.det_bs, max_img_size=args.det_mis, device=args.device)
    patches, det_meta = imgs_det2patches(raw_imgs, *detector(raw_imgs), args.max_instances)
    if len(patches) == 0:
        raise SystemExit('no person detected')
    pipeline = build_inference_pipeline(model_root=args.model_root, device=args.device)
    pd_params, pd_cam_t = [], []
    for bw in asb(total=len(patches), bs_scope=args.rec_bs, enable_tqdm=True):
        x = ((patches[bw.sid:bw.eid] - IMG_MEAN_255) / IMG_STD_255).transpose(0, 3, 1, 2)
        with torch.no_grad():
            o = pipeline(x)
        pd_params.append({k: v.detach().cpu().clone() for k, v in o['pd_params'].items()})
        pd_cam_t.append(o['pd_cam_t'].detach().cpu().clone())
    pd_params = assemble_dict(pd_params, expand_dim=False)
    pd_cam_t = torch.cat(pd_cam_t, dim=0)
    dump = {'patch_cam_t': pd_cam_t.numpy(), **{k: v.numpy() for k, v in pd_params.items()},
            'full_cam_t': full_cam_t_of(pd_cam_t, raw_imgs, det_meta)}
    res, j = [], 0
    for i in range(len(raw_imgs)):
        k = det_meta['n_patch_per_img'][i]
        r = {key: v[j:j + k] for key, v in dump.items()}
        r['bbx_cs'] = det_meta['bbx_cs_per_img'][i]
        j += k
        res.append(r)
    np.save(root / f"{pipeline.name}-{meta['seq_name']}.npy", res)
    print(f"{len(raw_imgs)} frames, {len(patches)} detections -> {root}")


if __name__ == '__main__':
    main()
