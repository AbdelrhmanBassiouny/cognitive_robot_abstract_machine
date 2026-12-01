# krrollywood — standing rules

- krrollywood is the crollywood package of #472 (renamed from cramcorder upstream on cram2#742, then to krrollywood); it lives in its own repository, cram2/crollywood, and #472 is never merged.
- krrollywood depends on krrood, krrood_image and libraries outside this repository; once krrollywood-on-krrimage lands, never on semantic_digital_twin.
- #429 (general-video-production's icra-video-on-core) imports krrollywood: post every API change it must follow on that plan's tracking issue #471, which already lists the earlier ones.
- krrood_image design decisions live in https://claude.ai/artifact/SCiXWvLcV7mequpATSTrsS (shared with domain-models, which builds image extensions on krrimage); read it before starting or resolving krrimage.
- Never duplicate a class to drop a dependency, and never keep two implementations of one concept. A move breaks the old imports: nothing is re-exported from the old module, and the same PR migrates every import in the workspace (cram2#835 review).
- A space is a point set (ImagePlane); values are CoordinateRepresentations of a CoordinateSystem on it. One image plane per sensor, shared by every image it takes; an image is pixels in an ImageCoordinateSystem on it. Where and when an image was taken is a Capture role on the image, never fields of the image.
