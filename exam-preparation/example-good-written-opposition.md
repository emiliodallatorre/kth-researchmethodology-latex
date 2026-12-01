# Example of a good written opposition

> Transcribed from `Lidia_Fernandez_Garces-Opposition-for-group_xx-20171205.pdf` (8 pages), given as an example of a good opposition. The PDF has three parts: the two-page opposition report on the course template, the reviewer's annotations on the draft report, and the annotated draft report itself (six pages; the authors' names are blacked out in the PDF). This example follows an older template (2017). The current assignment structure is in [written-opposition-report.md](written-opposition-report.md).

---

## Part 1: Opposition report

II2202, Fall 2015, Period 1 / Period 1-2 — Template for written opposition — 2017-12-05

**Reviewer:** Lidia Fernández Garcés

### Critique the organization, structure, and layout of the report

- I would suggest numbering all the sections and subsections.
- Do not forget to add numbered captions to all figures and tables.
- I imagine this is because this is a draft and not the final version, but there is not strong cohesion in the document. I am missing nice introduction to that each section and the end of one leading to the beginning of the next. In general, I have the feeling that each sections are very disconnected from each other, instead of each one leading to the next.

### Critique the literature study

- I miss some structure in the literature review. You start immediately with the technologies that you are going to use later. Maybe you can add a small paragraph introducing why are you going to present these approaches.
- In the last paragraph you present some related work in which you have inspired. That is good, but a bit scarce. Maybe you can add more related work here (for example, methods that use texture details to detect fakes).
- What is RGB, HSV and YCC? You explain this on the methods, and I think it fits better in the literature review.
- The idea is there, but I think it should be better presented to people that do not know anything about the topic, and it should be better concatenated: it goes directly to the topic without any explanation.

### Critique the method (or methods) used

- I am not sure that you have identified correctly the method, but I am not an expert neither. I wouldn't say that you use 'empirical research': I think you use 'applied research' ("Applied research method involves answering specific questions or solving known and practical problems"). I think you are answering a very specific question: how to build a framework that can avoid spoofing attack? And you provide an answer to that question, so I think it is easy to fit this project into 'applied research'. 'Empirical research' relies more on experiences and observation: for example, if you carry out a study analyzing different anti-spoofing methods and carry out experiment to measure their degree of accuracy, then it would be empirical research.

### Critique the conclusions: Are they relevant, meaningful, and follow from the discussion? Who should act, based upon these conclusions, and what should they do?

- There are no conclusions yet.

### Are the references appropriate, complete, and used properly? Are there any obviously missing references?

- In general, there is a lack of references. In the introduction, there is not even one. When you make statements (e.g. "The most common danger is different kinds of spoofing attacks.") you should provide with a source to support that statement (Who says so and why?). Also, when you mention thecnologies or algorithms (e.g. Suppor Vector Machine) you should provide a source for the reader to expand its knowledge about it: they might not know what you are talking about and they need some reference to find out.
- Several references are not appropriately mentioned. Sometimes you used numbers ([2], [3], etc), and sometimes you use names (Ojala et al., Jae Young Choi et al.) After the name, you should also add the number: if not, it is difficult for the reader to find the reference.
- You have 15 references, but I can only see 5 of them used. Are you not using the other 10?

### Critique the abstract

- There is not a proper analysis of the "character of the most common spoofing attacks", a mention, so I think the abstract is inaccurate there.
- The first sentence summarizes perfectly the idea of the paper.
- The second sentence is not very accurate: there is not thorough analysis of common spoofing attacks, just a mention in the literature. You can maybe say better "We propose a framework that tackles the most common spoofing attacks by combining texture detection and motion detection.".
- I imagine that the last phrase is still open to changes since you have not finished the implementation yet.

### Now is the time to identify anything which is false, incorrect, misleading, or unclear.

- You said that you carried out an analysis of "the characters of the most common spoofing attacks". If you say that, you should have a section in method explaining how are you going to carry out the analysis, and a section in results with the results. If not, you cannot say that you have performed an analysis.
- I think the research question is not stated clearly in the paper. From your draft, I infer that your research question is something like "How can we develop an anti-spoofing attack model?".

---

## Part 2: Annotations on the draft report

The reviewer highlighted passages in the draft and attached comments. Highlights without a comment are marked "(no comment)".

| Report page | Annotated text | Comment |
| --- | --- | --- |
| 1 (Abstract) | "characters" | Do you mean "characteristics"? |
| 1 (Introduction) | "In recent years, face recognition technology has been applied to several areas, e.g. user authentication, phone unlocking and mobile payment." | Reference? |
| 1 (Introduction) | "The most common danger is different kinds of spoofing attacks." | Reference? |
| 1 (Introduction) | "Generally, the resources used in spoofing attacks can be classified to three classes: photo, video and 3D models." | Reference? |
| 2 (Introduction) | "T" in "Finally, The framework" | (no comment; capital letter after a comma) |
| 2 (Theoretical Framework) | "When using printed photos or videos as spoofing resources, the texture details of the printed face or face displayed on the screen have significant differences from the real human face." | Reference? |
| 2 (Theoretical Framework) | "Local Binary Patterns(LBP)" | Reference? |
| 2 (Theoretical Framework) | "Support Vector Machine(SVM) model" | Reference? |
| 2 (Theoretical Framework) | "In addition, some researchers also proposed the methods of motion detection" | Reference? |
| 3 (Research hypotheses) | "there are several mature methods for anti-spoofing attacks." | Double negation. "… there are several methods to avoid spoofing-attacks." or "there are several mature anti-spoofing methods". |
| 3 (Research hypotheses) | "?" at the end of "…if we can make some improvements to the algorithms?" | This sentence does not have the structure of a question. |
| 3 (Methods, Color Spaces) | "can not separated well" | "cannot be separated well" |
| 3 (Methods, Color Spaces) | The explanation of the HSV and YCbCr color spaces | This explanations fit better in the literature review. Also, you should add a reference for this. |
| 3 (Methods, Texture representation) | "Ojala et al." | Number of reference? |
| 4 (Methods, Texture representation) | "Jae Young Choi et al." | Number of reference? |
| 4 (Methods, Motion based face anti-spoofing) | The block diagram | You need a caption for this figure |

---

## Part 3: The annotated draft report

> Reproduced as it appears in the PDF, including its typos and errors, since these are what the reviewer commented on.

# Countermeasures to spoofing attacks in face recognitions

*[Authors' names blacked out]*

### Abstract

The paper introduces a new framework that could help a face recognition system be immune to common spoofing attacks. After analyzing the characters of the most common spoofing attacks, we propose a framework that combines texture detection and motion detection. This framework can distinguish the differences between real users and photos, videos and 3D models. After testing with standard open source libraries, the framework did not reduce the identification rate of real user and only 1.52% of attacks on the PHOTO-ATTACK database are evaded.

### Introduction

In recent years, face recognition technology has been applied to several areas, e.g. user authentication, phone unlocking and mobile payment. This provides people with more convenience in their daily life, but also brings some hidden dangers. The most common danger is different kinds of spoofing attacks. By acquiring certain face information from users, the malicious persons could cheat a face recognition system and gain the authority.

Generally, the resources used in spoofing attacks can be classified to three classes: photo, video and 3D models. These three kinds of resources provide only partial information about the user. Therefore, by finding the missing information and using the missing information as detection criteria, we can defend this kind of spoofing. As a result, the first part of this paper analyzes different kinds of spoofing methods.

Then, after considering the results of the first part, we propose to combine texture detection and motion detection. The detailed algorithms will be discussed in the second part.

Because the framework uses two different detection methods, the question of how to combine them together and build the work pipeline are considered. It has been recently shown [3], that multimodal systems, if naively tunned, are intrinsically less secure than unimodal ones. In section 3, the work construction will be discussed.

Finally, The framework will be tested on real datasets. We will give a complete evaluation for our framework and the results will be used to compare our framework with other research groups.

### Theoretical Framework

When using printed photos or videos as spoofing resources, the texture details of the printed face or face displayed on the screen have significant differences from the real human face. This differences are mainly about the real shape and partial highlight. To quantify this kind of difference, we use a simple but efficient color Local Binary Patterns(LBP) descriptor to extract the joint color-texture information from the face images. With this descriptor, each image band will generate an uniform LBP histogram. Then three histograms are concatenated to form the descriptor. Besides, to find out which color space can perform best in separating real faces from fake ones, three color spaces, which are RGB, HSV and YC<sub>b</sub>C<sub>r</sub>, are used. Finally the color LBP features generated from face images are used to train a Support Vector Machine(SVM) model, after that we can get a classifier to distinguish the texture difference.

In addition, some researchers also proposed the methods of motion detection. The most fundamental method is tracking the motion of eyes. In [3] and [4], G. Pan et al bring a real-time liveness detector specifically designed to counter photo-spoofing using spontaneous eye-blinks and got 92% correct rate on a disjoint dataset of short video clips of eye-blinks and spoofing attempts using photographs. In [5], the authors propose a method using motion estimation by Optical Flow (OF). Movement of planar objects is categorized as translation, rotation, normal or swing and 8 quantities that express the amount of these movements extracted from the analyzed pre-cropped face. For our framework, we developed an interaction part, where users are asked to blink at a certain time. After detecting the blink, the system takes the results of OF into consideration and make a judgement whether the input is spoofing or not.

### Research hypotheses

As we previously noted, there are several mature methods for anti-spoofing attacks. Therefore, one of our research goal is to implement several of these methods in our framework and try to figure out if we can make some improvements to the algorithms? In addition, all methods have limitations. Hence we construct a better pipeline to combine some methods together. New framework can have a better performance and the detailed evaluation will be discussed in the Results and Analysis section.

### Methods

The project will use the empirical method, because we do not have enough time to find a model that could completely defend against all kinds of spoofing attacks. All we could do is selecting useful features with our experience and then test them to prove our assumption.

**(1) Color LBP based face anti-spoofing**

- **Color Spaces**

Normally RGB is the first choice in color space for analyzing color images. While luminance and chrominance can not separated well, thus we still consider another two color spaces, namely HSV and YC<sub>b</sub>C<sub>r</sub>. In HSV color model, it is named for three values - Hue, Saturation and Value. Hue and saturation can represent the chrominance of the image and value defines the luminance. YC<sub>b</sub>C<sub>r</sub> color model divides RGB space into chrominance blue(C<sub>b</sub>) and chrominance red(C<sub>r</sub>) and luminance(Y).

- **Texture representation**

The LBP descriptor is originally from Ojala et al., which is a highly discriminative gray-scale texture descriptor. A binary code is calculated in every pixel in an image by thresholding a circularly symmetric neighborhood with the value of the central pixel. Lastly, the occurrences of each binary patterns are shown in a histogram. In this paper, we use the color LBP descriptor from Jae Young Choi et al.,which is modified from gray-scale for color space. The LBP operator generates one histogram on each color band and after that histograms are concatenated to form the final color descriptor, which will be fed in SVM classifier.

**(2) Motion based face anti-spoofing**

*[Figure without caption: a block diagram. Optical Flow Estimation → (X,Y) → r,θ → Histogramming (with Face Locations as an input) → χ² Matching → Windowing → Binary Classifier → Spoof/Not Spoof. The blocks from (X,Y) → r,θ to Windowing are grouped under the label "Feature Extraction".]*

- **Feature extraction**

a) We first compute the direction θ of motion for every pixel using the horizontal and vertical orientations according to a simple cartesian to polar coordinate transformation.

b) The histogram computation unit calculates the normalized histograms for face and background regions solely based on the quantized angle for every flow field frame.

c) The next block in the feature extraction computes the χ<sup>2</sup> distance, between the angle histograms of face and background regions.

d) The windowing unit averages the χ<sup>2</sup> scores over a window size of N frames, with a possible specified overlap size (also in number of frames).

- **Binary Classifier**

The scores computed from the windowing unit are fed to the binary classifier, which detects the spoofing attacks based on a threshold on the equal error rate(EER) tunned at the development set. Ideally, the attacks are expected to have scores close to 0.

### Results and Analysis

After the framework is constructed, we will test it together with several open source libraries, like Photo-Attack. All of these libraries provide a large number of different spoofing attacks. We will evaluate the performance of our framework from following aspects:

1. The identification rate of a real human face. Because the framework will be added to a traditional face recognition system, we hope that our framework will not reduce the identification rate of the original system. In other words, real users should not be recognized as attempts.
2. The identification rate of spoofing. This result is the key part to prove that our framework can really do something useful.
3. The identification time. We hope the whole process will be correct and quick.

During the testing, we will carefully analysis every problem that we encounter and modify the framework based on these problems. Therefore, the testing and implement process will be tightly connected.

Table: The results of method Color LBP still need to be finished

| Method | EER % | HTER % |
| --- | --- | --- |
| Grey-scale-LBP | | |
| RGB-LBP | | |
| HSV-LBP | | |
| YCbCr-LBP | | |

EER-Equal Error Rate HTER-Half Total Error Rate

Ps. The workload of programming the system is much heavier than our expectation. Therefore, we have not built a system that could work well enough to be evaluated on the dataset. We will push harder in the next two weeks and ensure we could really realize the system and get results data.

### References

[1] A. Anjos, M. M. Chakka, and S. Marcel, "Motion-based countermeasures to photo attacks in face recognition," IET Biometrics, vol. 3,no. 3, pp. 147–158, 2013.

[2] R. N. Rodrigues, L. L. Ling, and V. Govindaraju, "Robustness of multimodal biometric fusion methods against spoof attacks," Journal of Visual Language and Computing, 2009.

[3] G. Pan, Z. Wu, and L. Sun, "Liveness detection for face recognition," Recent Advances in Face Recognition, pp. 109–124, December, 2008.

[4] G. Pan, L. Sun, Z. Wu, and S. Lao, "Eyeblink-based anti-spoofing in face recognition from a generic webcamera," IEEE 11th International Conference on Computer Vision (2007), pp. 1–8, 2007.

[5]W.Bao,H.Li,N.Li,andW.Jiang,"Alivenessdetectionmethodforfacerecognitionbasedonopticalflowfield,"in2009International Conference on Image Analysis and Signal Processing. IEEE, 2009, pp. 233–236.

[6]T. Ojala,M. Pietikainen, and T.Maenpaa, "Multiresolution gray-scale and rotation invariant texture classification with local binary patterns," IEEE Transactions on Pattern Analysis and Machine Intelligence (PAMI), vol. 24, no. 7, pp. 971–987, Jul 2002.

[7]Jae Young Choi, K.N. Plataniotis, and Yong Man Ro, "Using colour local binary pattern features for face recognition," in IEEE International Conference on Image Processing (ICIP), Sept 2010, pp. 4541–4544.

[8] O. Kahm and N. Damer, "2d face liveness detection: An overview," inb Biometrics Special Interest Group (BIOSIG), 2012 BIOSIG-Proceedings of the International Conference of the. IEEE, 2012, pp. 1–12.

[9] A. Anjos, M. M. Chakka, and S. Marcel, "Motion-based countermeasures to photo attacks in face recognition," IET Biometrics, vol. 3,no. 3, pp. 147–158, 2013.

[10] Wild P, Radu P, Chen L, et al. Robust multimodal face and fingerprint fusion in the presence of spoofing attacks[J]. Pattern Recognition, 2016, 50: 17-25.

[11] Boulkenafet Z, Komulainen J, Hadid A. face anti-spoofing based on color texture analysis[C]//Image Processing (ICIP), 2015 IEEE International Conference on. IEEE, 2015: 2636-2640.

[12] Galbally J, Marcel S, Fierrez J. Image quality assessment for fake biometric detection: Application to iris, fingerprint, and face recognition[J]. Image Processing, IEEE Transactions on, 2014, 23(2): 710-724.

[13] Chingovska I, Rabello dos Anjos A, Marcel S. Biometrics evaluation under spoofing attacks[J]. Information Forensics and Security, IEEE Transactions on, 2014, 9(12): 2264-2276.

[14] Pinto A, Robson Schwartz W, Pedrini H, et al. Using visual rhythms for detecting video-based facial spoof attacks[J]. Information Forensics and Security, IEEE Transactions on, 2015, 10(5): 1025-1038.

[15] Gragnaniello D, Poggi G, Sansone C, et al. An investigation of local descriptors for biometric spoofing detection[J]. Information Forensics and Security, IEEE Transactions on, 2015, 10(4): 849-863.

[16] Kim W, Suh S, Han J J. Face Liveness Detection From a Single Image via Diffusion Speed Model[J]. Image Processing, IEEE Transactions on, 2015, 24(8): 2456-2465.

[17] Pinto A, Pedrini H, Robson Schwartz W, et al. Face Spoofing Detection Through Visual Codebooks of Spectral Temporal Cubes[J]. Image Processing, IEEE Transactions on, 2015, 24(12): 4726-4740.

[18] Wen D, Han H, Jain A K. Face spoof detection with image distortion analysis[J]. Information Forensics and Security, IEEE Transactions on, 2015, 10(4): 746-761.
