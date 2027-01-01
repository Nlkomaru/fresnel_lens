#import "@preview/charged-ieee:0.1.4": ieee

#show: ieee.with(
  title: [Optical Features of Fresnel Lenses and Simulation on Unity ShaderLab/GLSL],
  abstract: [
    We investigate the optical features of Fresnel lenses in order to reproduce lighthouse lenses and other glass objects in Blender and Unity (VRChat).
    We summarize refraction and dispersion, surface reflection, thickness-dependent coloration, and manufacturing imperfections, and organize them into interchangeable YAML glass presets and a parametric procedure for generating the lens geometry.
  ],
  authors: (
    (
      name: "Nikomaru",
      location: "Nagano, Japan",
      email: "virtual@nikomaru.dev",
    ),
  ),
  index-terms: ("ShaderLab", "GLSL", "Fresnel lens", "Optical feature"),
  bibliography: bibliography("works.bib"),
)

#show raw: set text(font: "DejaVu Sans Mono", size: 0.8em)
#show figure.where(kind: table): set figure(supplement: [Table])
#set table(inset: 4pt, stroke: (x, y) => (
  top: if y <= 1 { 0.5pt },
  bottom: 0.5pt,
))

#figure(
  image("figures/lighthouse_lens.jpg"),
  caption: [A lighthouse Fresnel lens at Museum Meiji-Mura @meijimura_lighthouse (photo by the author)],
) <fig-lamp>

= Introduction

The Fresnel lens is a type of optical lens invented by Augustin-Jean Fresnel in the 19th century for use in lighthouses (@fig-lamp).
Its design allows for a large aperture and short focal length without the weight and bulk of a conventional lens by dividing the lens into a set of concentric annular sections.
This makes it both lightweight and highly efficient at focusing light.
In this project, I investigate the optical properties of Fresnel lenses as a basis for a shader implementation that visually replicates their characteristic appearance.

The glass type is made interchangeable through YAML presets, whose parameters are organized along four axes:

+ *Refraction and dispersion*: refractive index $n_d$, Abbe number $V_d$, and the Sellmeier and Cauchy equations.
+ *Reflection*: Snell's law and the Fresnel equations (Schlick approximation).
+ *Absorption*: thickness-dependent transmission color given by the Beer--Lambert law, such as the blue-green tint caused by $"Fe"^(2+)$ in soda-lime glass.
+ *Manufacturing imperfections*: surface waviness, micro-roughness, striae, bubbles, edge bevels, and mold draft angles.

@fig-lens shows a lens rendered from one of these presets and the geometry described in @sec-geometry.

#figure(
  image("figures/fresnel_lens.png"),
  caption: [Fresnel lens made of hand-cast soda-lime glass, rendered in Cycles],
) <fig-lens>

= Refraction and Dispersion

== Fraunhofer Lines

The refractive index and dispersion of optical glass are defined at the standard wavelengths listed in @tab-lines @schott_optical_glass @refractiveindex_info.

#figure(
  table(
    columns: 4,
    align: (center, center, left, left),
    [*Line*], [*$lambda$ [nm]*], [*Element*], [*Role*],
    [$F$], [486.13], [Hydrogen (blue)], [Short-wavelength reference],
    [$d$], [587.56], [Helium (yellow)], [Reference index $n_d$],
    [$e$], [546.07], [Mercury (green)], [Index $n_e$ (JIS, Europe)],
    [$C$], [656.27], [Hydrogen (red)], [Long-wavelength reference],
  ),
  caption: [Fraunhofer lines used to characterize optical glass],
) <tab-lines>

== Abbe Number

The Abbe number $V_d$ is a dimensionless measure of how weakly a glass disperses light relative to its refractive index; a lower value means stronger chromatic aberration.

$ V_d = (n_d - 1) / (n_F - n_C) $

- *$V_d > 55$ (crown glasses)*: low dispersion with mild color fringes.
- *$V_d < 50$ (flint glasses)*: high dispersion. The prism angles of a Fresnel lens produce strong spectral fire.

A real-time shader (e.g., one based on `GrabPass`) can approximate dispersion by evaluating the indices $(n_R, n_G, n_B)$ at three wavelengths, $lambda_R = 656.3$ nm, $lambda_G = 587.6$ nm, and $lambda_B = 486.1$ nm, and sampling the background three times.
@fig-dispersion applies this three-wavelength ray tracing to an N-SF11 lens.

#figure(
  image("figures/chromatic_aberration.png", width: 65%),
  caption: [Chromatic aberration of a grid seen through an N-SF11 Fresnel lens],
) <fig-dispersion>

== Dispersion Equations

The index $n(lambda)$ at a wavelength $lambda$ [μm] is computed with either the accurate Sellmeier equation or the lightweight Cauchy equation.
The three-term Sellmeier equation is the standard form in the SCHOTT glass catalog:

$ n^2(lambda) - 1 = (B_1 lambda^2) / (lambda^2 - C_1) + (B_2 lambda^2) / (lambda^2 - C_2) + (B_3 lambda^2) / (lambda^2 - C_3) $

The Cauchy equation is an approximation suited to shaders:

$ n(lambda) = A + B / lambda^2 + C / lambda^4 $

Each YAML preset holds either `sellmeier` or `cauchy` coefficients. If neither is present, a two-term Cauchy approximation is derived from $n_d$ and $V_d$:

$ B = (n_F - n_C) / (1 / lambda_F^2 - 1 / lambda_C^2), quad A = n_d - B / lambda_d^2 $

= Glass Presets

@tab-presets lists the optical constants of the glasses and resins provided as YAML presets for lenses and prisms.

#figure(
  placement: top,
  scope: "parent",
  table(
    columns: 6,
    align: (left, center, center, left, left, left),
    [*Preset ID*], [*$n_d$*], [*$V_d$*], [*Type*], [*Color and absorption*], [*Typical use*],
    [`soda_lime_lighthouse`], [1.523], [60.0], [Soda-lime], [Pale blue-green ($"Fe"^(2+)$ absorption)], [Lighthouse Fresnel lenses],
    [`n_bk7`], [1.5168], [64.17], [Borosilicate crown], [Colorless, high transmission], [Precision optics],
    [`n_f2`], [1.6201], [36.43], [Flint], [Nearly colorless, medium to high dispersion], [Prisms and spectral works],
    [`n_sf11`], [1.7847], [25.68], [Dense flint], [Slightly yellow, high index, strong dispersion], [Strong rainbow effects],
    [`pmma_acrylic`], [1.4906], [53.2], [Acrylic resin], [Colorless, lightweight], [Modern thin Fresnel lenses],
    [`historical_handcast`], [1.525], [58.0], [Cast soda-lime], [Deep blue-green with bubbles and striae], [Vintage lighthouses, old glass],
  ),
  caption: [Optical constants of the glass and resin presets @schott_optical_glass @refractiveindex_info @rubin1985sodalime],
) <tab-presets>

= Reflection and Absorption

== Fresnel Reflection

For light traveling from air ($n_1 = 1.0$) into glass ($n_2 = n_d$), the reflectance at normal incidence $F_0$ and at an incidence angle $theta$ is given by the Schlick approximation:

$ F_0 = ((n_1 - n_2) / (n_1 + n_2))^2 $

$ F(theta) = F_0 + (1 - F_0) (1 - cos theta)^5 $

Soda-lime glass ($n_d = 1.523$) gives $F_0 approx 0.043$ (about 4.3%), while dense flint glass ($n_d = 1.785$) gives $F_0 approx 0.079$ (about 7.9%). Denser glass therefore reflects more strongly and looks harder.

== Blue-Green Tint by Beer--Lambert Absorption

Thick soda-lime glass in lighthouses looks blue-green at cut faces and step edges because iron impurities, mainly ferrous ions $"Fe"^(2+)$, absorb red to near-infrared light while transmitting relatively more blue and green @rubin1985sodalime.

For an optical path length $d$ [m] and an absorption coefficient $alpha_c$ [$"m"^(-1)$], the transmittance $T_c$ follows the Beer--Lambert law:

$ T_c (d) = exp(-alpha_c d) quad (c in \{R, G, B\}) $

- *Thin parts* ($d = 5$ mm) look almost colorless.
- *Thick parts and edges* ($d >= 50$ mm) look distinctly blue-green, since $alpha_R > alpha_G, alpha_B$ removes red light.

A shader can estimate $d$ from a depth or thickness buffer, or from the distance to the back faces. In Blender, the effect is reproduced with a `Volume Absorption` node.

= Manufacturing Imperfections

Ideal optical surfaces alone do not capture the look of real lighthouse lenses or historical glass. Imperfections are therefore modeled with the parameters in @tab-noise.

#figure(
  placement: top,
  scope: "parent",
  table(
    columns: 4,
    align: left,
    [*Parameter*], [*Physical origin*], [*Visual effect*], [*Reproduced in*],
    [`surface_roughness`], [Polishing quality, fine scratches], [Blurred transmission, wider highlights], [Shader roughness / BSDF],
    [`waviness_amplitude`], [Surface undulation from casting and polishing], [Gentle distortion of reflections and caustics], [Normal / bump noise],
    [`waviness_scale`], [Spatial frequency of the undulation], [Broad distortion or fine ripples], [Noise scale],
    [`striae_strength`], [Striae (internal index inhomogeneity)], [Streaky distortion from local changes in $n$], [IOR map / 3D noise],
    [`bubble_density`], [Bubbles trapped during melting], [Internal point highlights and scattering], [Volume / scatter / texture],
    [`edge_bevel_m`], [Chipped or rounded prism tips], [Wider edge highlights, stray light], [Mesh / profile generation],
    [`draft_angle_deg`], [Draft for mold release], [Slightly inclined riser walls], [Mesh / profile generation],
  ),
  caption: [Imperfection parameters derived from manufacturing accuracy and aging],
) <tab-noise>

= Lens Geometry Generation <sec-geometry>

A shape like `Fresnel_lens2.glb`, in which a spherical lens is sliced horizontally and each annular zone is lowered onto the base plane, is generated parametrically as follows.

+ *Optical design*: The curvature radius $R_c$ of the spherical surface is derived from the target focal length $f$ and the index $n_d$ using the thin-lens approximation. It can also be given directly as `curvature_radius`.
  $ R_c = f (n_d - 1) $
+ *Zone slicing*: The lens is divided into $N$ zones from the center outward: a central bull's-eye and concentric prisms. The sphere is sliced at equal height intervals.
+ *Risers and draft*: The riser wall of each zone is inclined by `draft_angle_deg` to form a realistic prism profile, which is revolved into a closed manifold mesh with its flat back at $z = 0$.
+ *Glass material*: A preset in `~scripts/glasses/*.yaml` sets the IOR, dispersion (in Blender versions that support it), roughness, absorption, and a procedural bump for the imperfections.

= Future Work

+ Add an exporter that generates Unity materials and HLSL constants (`n_R`, `n_G`, `n_B`, `F_0`, `absorption_rgb`) from the YAML presets.
+ Implement a VRChat shader that combines three-wavelength refraction through `GrabPass` (or a single-pass approximation) with Beer--Lambert absorption.
+ Combine the lens with a lighthouse frame of brass or black-painted ribs, and bake or project the caustics onto the surrounding walls.
