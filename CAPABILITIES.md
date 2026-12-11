# Eitan Alroy · Engineering Portfolio

**Android engineer · Kotlin / Java · Platform integration**

I build Android software where the hard part is making an interface behave reliably across devices, system APIs and imperfect inputs. These projects show the decisions behind the code, not just the features.

## 01 · Make a system feature feel native

**[Pointify](https://github.com/alroy214/Pointify) · Released Android app**

The goal was to let people design a mouse pointer and use it across apps on supported Samsung devices. Instead of drawing an overlay cursor, Pointify applies a native system pointer. The editor separates **save**, **preview** and **apply**: editing a design should not change the pointer the user is currently using. Bitmap density and the hotspot are treated separately so the visible pointer and its click point stay aligned.

**Evidence:** [App and compatibility notes](https://github.com/alroy214/Pointify#compatibility) · [Signed releases](https://github.com/alroy214/Pointify/releases)

## 02 · Publish the recipe, not the image

**[Pointify Community](https://github.com/alroy214/Pointify/pull/114) · In development**

How do you let people share an animated cursor without running a general-purpose image host? I changed what gets uploaded: Pointify sends a recipe for the cursor, not a file. A server recreates the PNG or GIF from that recipe, so visitors can see the result without installing the model. The design uses a fast primary renderer, a queued backup and one shared quota, so changing servers doesn't change the rules.

**Evidence:** [Implementation and emulator tests](https://github.com/alroy214/Pointify/pull/114)

## 03 · Keep interactive pipelines responsive

**[Scan](https://github.com/alroy214/Scan) · Computer vision prototype**

Camera frames arrive faster than face detection can always process them. Rather than letting old frames pile up, the app drops new frames while a detection is in progress. It then maps results from camera coordinates to screen coordinates, accounting for rotation, scale and front-camera mirroring before drawing the overlay.

**Evidence:** [Face detection implementation](https://github.com/alroy214/Scan/blob/master/app/src/main/java/com/sixoversix/scan/utils/facedetector/FaceDetector.kt) · [Pipeline overview](https://github.com/alroy214/Scan#engineering-approach)

## 04 · Make state and constraints explicit

**[Vuelty](https://github.com/alroy214/Vuelty) · Early Android preview**

A trip calendar needs to keep plans editable without inventing facts. Vuelty uses a native Kotlin and Jetpack Compose calendar, and its local text import leaves missing arrival times unspecified. The project includes an interactive web reference and a GitHub Actions workflow that builds, tests and exports a debug APK.

**Evidence:** [Project and preview scope](https://github.com/alroy214/Vuelty#readme)

[Back to my GitHub profile](https://github.com/alroy214)
