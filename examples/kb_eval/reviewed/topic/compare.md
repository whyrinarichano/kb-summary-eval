# 요약 포함량 측정 방법 비교 (보고서 135건, 문장 7544개)

트리플: 문장당 평균 3.76개, 트리플 없는 문장 0개

## 주제 클러스터 품질 (유형 | 인코더)

| 그룹 | 방법 | 주제 수 | kNN 이웃 유지 | 판정 짝 같은 주제 | 우연 | lift |
|---|---|---|---|---|---|---|
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.7 | 22 | 0.5876 | 0.6805 | 0.0574 | 11.86 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a1.0 | 21 | 0.4359 | 0.6959 | 0.0606 | 11.48 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 23 | 0.6046 | 0.6143 | 0.0549 | 11.19 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a1.0 | 21 | 0.6284 | 0.6325 | 0.0591 | 10.69 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 20 | 0.709 | 0.5756 | 0.0617 | 9.33 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.5 | 19 | 0.6965 | 0.6087 | 0.0657 | 9.26 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.7 | 18 | 0.7275 | 0.583 | 0.0663 | 8.79 |
| 정기 시황|ko-sroberta-multitask | snn | 31 | 0.6315 | 0.3666 | 0.0428 | 8.56 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 16 | 0.7921 | 0.5396 | 0.0762 | 7.08 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 23 | 0.9717 | 0.3885 | 0.0551 | 7.06 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.5 | 18 | 0.8058 | 0.5378 | 0.0772 | 6.97 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 21 | 0.9828 | 0.4058 | 0.0608 | 6.68 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 21 | 0.9607 | 0.4104 | 0.0632 | 6.5 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 21 | 0.9433 | 0.4249 | 0.0654 | 6.5 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.3 | 17 | 0.8245 | 0.5093 | 0.0786 | 6.48 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.3 | 19 | 0.8904 | 0.4566 | 0.0706 | 6.47 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 19 | 0.8817 | 0.4566 | 0.0721 | 6.34 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.1 | 20 | 0.966 | 0.3979 | 0.0649 | 6.13 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 21 | 0.964 | 0.4151 | 0.0691 | 6.01 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.1 | 19 | 0.947 | 0.4044 | 0.0678 | 5.96 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 19 | 0.9941 | 0.4226 | 0.0763 | 5.53 |
| 정기 시황|ko-sroberta-multitask | knn | 18 | 1.0 | 0.4268 | 0.0808 | 5.28 |
| 이슈|ko-sroberta-multitask | snn | 24 | 0.6357 | 0.7509 | 0.0617 | 12.18 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.3 | 19 | 0.9515 | 0.8119 | 0.0698 | 11.63 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.5 | 18 | 0.9594 | 0.8129 | 0.0701 | 11.6 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 19 | 0.979 | 0.8067 | 0.071 | 11.36 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 18 | 0.9546 | 0.8275 | 0.0732 | 11.3 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.1 | 18 | 0.983 | 0.7926 | 0.0707 | 11.21 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a1.0 | 17 | 0.8534 | 0.8593 | 0.0775 | 11.09 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.3 | 18 | 0.9749 | 0.8061 | 0.0731 | 11.03 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.1 | 18 | 0.9916 | 0.7801 | 0.0714 | 10.92 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 18 | 0.9899 | 0.7723 | 0.0709 | 10.9 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 17 | 0.9157 | 0.8593 | 0.08 | 10.74 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 17 | 0.9716 | 0.8155 | 0.0761 | 10.72 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 18 | 0.9846 | 0.7754 | 0.0727 | 10.66 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.7 | 17 | 0.8933 | 0.8489 | 0.0799 | 10.63 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 17 | 0.9705 | 0.8093 | 0.0767 | 10.55 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.5 | 17 | 0.9214 | 0.8447 | 0.0803 | 10.52 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.7 | 17 | 0.9447 | 0.8364 | 0.0795 | 10.52 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 17 | 0.9905 | 0.8004 | 0.0763 | 10.5 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 17 | 0.9967 | 0.7983 | 0.0768 | 10.4 |
| 이슈|ko-sroberta-multitask | knn | 17 | 1.0 | 0.7895 | 0.0761 | 10.38 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a1.0 | 17 | 0.9238 | 0.8385 | 0.0808 | 10.38 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 18 | 0.9385 | 0.8239 | 0.0796 | 10.35 |
| 정기 시황|KURE-v1 | kgn_overlap_a1.0 | 21 | 0.4653 | 0.7057 | 0.0606 | 11.65 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a1.0 | 23 | 0.6285 | 0.6632 | 0.0573 | 11.58 |
| 정기 시황|KURE-v1 | kgn_jaccard_a1.0 | 21 | 0.6501 | 0.6917 | 0.0602 | 11.49 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.7 | 21 | 0.623 | 0.7178 | 0.0639 | 11.23 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.5 | 21 | 0.7103 | 0.7118 | 0.0661 | 10.76 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.7 | 21 | 0.7205 | 0.6884 | 0.0652 | 10.56 |
| 정기 시황|KURE-v1 | snn | 26 | 0.6349 | 0.5588 | 0.0535 | 10.45 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.3 | 21 | 0.8691 | 0.6497 | 0.063 | 10.32 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.7 | 22 | 0.7377 | 0.6712 | 0.0656 | 10.23 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.5 | 20 | 0.8041 | 0.6791 | 0.0679 | 10.0 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.7 | 20 | 0.9516 | 0.6241 | 0.0635 | 9.83 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.5 | 20 | 0.7901 | 0.6842 | 0.0698 | 9.81 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.3 | 20 | 0.8188 | 0.7001 | 0.0738 | 9.49 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a1.0 | 20 | 0.9319 | 0.6124 | 0.0645 | 9.49 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.3 | 20 | 0.8781 | 0.6119 | 0.0653 | 9.37 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.1 | 19 | 0.9553 | 0.6381 | 0.0685 | 9.31 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.1 | 20 | 0.9389 | 0.6367 | 0.069 | 9.23 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.1 | 18 | 0.9588 | 0.6283 | 0.0701 | 8.96 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.5 | 18 | 0.9655 | 0.6115 | 0.0684 | 8.94 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.3 | 20 | 0.9787 | 0.6194 | 0.0694 | 8.93 |
| 정기 시황|KURE-v1 | knn | 19 | 1.0 | 0.5961 | 0.0715 | 8.33 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.1 | 19 | 0.9927 | 0.6348 | 0.0792 | 8.01 |
| 이슈|KURE-v1 | snn | 27 | 0.6498 | 0.853 | 0.053 | 16.11 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.7 | 22 | 0.9411 | 0.9046 | 0.0625 | 14.48 |
| 이슈|KURE-v1 | kgn_idf_cosine_a1.0 | 22 | 0.9204 | 0.9203 | 0.0637 | 14.44 |
| 이슈|KURE-v1 | kgn_overlap_a0.5 | 21 | 0.9244 | 0.9224 | 0.066 | 13.98 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.5 | 20 | 0.9571 | 0.9197 | 0.0667 | 13.79 |
| 이슈|KURE-v1 | kgn_jaccard_a0.5 | 20 | 0.9614 | 0.9229 | 0.0676 | 13.66 |
| 이슈|KURE-v1 | kgn_jaccard_a1.0 | 21 | 0.9261 | 0.914 | 0.0679 | 13.47 |
| 이슈|KURE-v1 | kgn_overlap_a0.7 | 20 | 0.9012 | 0.9203 | 0.0688 | 13.38 |
| 이슈|KURE-v1 | kgn_overlap_a1.0 | 20 | 0.8716 | 0.9067 | 0.0678 | 13.37 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.5 | 18 | 0.985 | 0.9192 | 0.069 | 13.32 |
| 이슈|KURE-v1 | kgn_jaccard_a0.1 | 20 | 0.992 | 0.913 | 0.0693 | 13.17 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.3 | 20 | 0.9907 | 0.9166 | 0.07 | 13.09 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.3 | 20 | 0.9731 | 0.9125 | 0.0701 | 13.02 |
| 이슈|KURE-v1 | kgn_jaccard_a0.3 | 18 | 0.9757 | 0.9161 | 0.0711 | 12.89 |
| 이슈|KURE-v1 | kgn_overlap_a0.3 | 19 | 0.9533 | 0.925 | 0.0718 | 12.88 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.7 | 20 | 0.9795 | 0.9203 | 0.0719 | 12.8 |
| 이슈|KURE-v1 | kgn_jaccard_a0.7 | 20 | 0.9472 | 0.9114 | 0.0717 | 12.72 |
| 이슈|KURE-v1 | kgn_overlap_a0.1 | 19 | 0.9831 | 0.9052 | 0.0712 | 12.71 |
| 이슈|KURE-v1 | kgn_adamic_adar_a1.0 | 18 | 0.9716 | 0.9145 | 0.0729 | 12.54 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.1 | 19 | 0.9967 | 0.9156 | 0.0744 | 12.3 |
| 이슈|KURE-v1 | knn | 19 | 1.0 | 0.9125 | 0.0754 | 12.11 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.1 | 18 | 0.9907 | 0.9161 | 0.0761 | 12.04 |

## 보고서별 점수: 평균과 순위 일치

| 방법 | 평균 | ρ vs nugget V_strict | ρ vs 사람 |
|---|---|---|---|
| emb_match@0.6|KURE-v1 | 0.8489 | 0.509 |  |
| emb_match@0.6|ko-sroberta-multitask | 0.7482 | 0.522 |  |
| emb_match@0.7|KURE-v1 | 0.6382 | 0.603 |  |
| emb_match@0.7|ko-sroberta-multitask | 0.5548 | 0.619 |  |
| emb_match@0.8|KURE-v1 | 0.3888 | 0.597 |  |
| emb_match@0.8|ko-sroberta-multitask | 0.3427 | 0.639 |  |
| lexical_match | 0.355 | 0.545 |  |
| nugget_a | 0.4554 | 0.79 |  |
| nugget_cover | 0.5757 | 0.652 |  |
| nugget_v_strict | 0.4062 | 1.0 |  |
| topic_cov|kgn_adamic_adar_a0.1|KURE-v1 | 0.8478 | 0.208 |  |
| topic_cov|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.8585 | 0.224 |  |
| topic_cov|kgn_adamic_adar_a0.3|KURE-v1 | 0.8456 | 0.222 |  |
| topic_cov|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.8674 | 0.34 |  |
| topic_cov|kgn_adamic_adar_a0.5|KURE-v1 | 0.851 | 0.224 |  |
| topic_cov|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.8553 | 0.33 |  |
| topic_cov|kgn_adamic_adar_a0.7|KURE-v1 | 0.8351 | 0.301 |  |
| topic_cov|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.8697 | 0.326 |  |
| topic_cov|kgn_adamic_adar_a1.0|KURE-v1 | 0.8374 | 0.198 |  |
| topic_cov|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.8784 | 0.343 |  |
| topic_cov|kgn_idf_cosine_a0.1|KURE-v1 | 0.8557 | 0.286 |  |
| topic_cov|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.8606 | 0.364 |  |
| topic_cov|kgn_idf_cosine_a0.3|KURE-v1 | 0.8603 | 0.278 |  |
| topic_cov|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8649 | 0.341 |  |
| topic_cov|kgn_idf_cosine_a0.5|KURE-v1 | 0.8556 | 0.198 |  |
| topic_cov|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.852 | 0.191 |  |
| topic_cov|kgn_idf_cosine_a0.7|KURE-v1 | 0.83 | 0.25 |  |
| topic_cov|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8185 | 0.268 |  |
| topic_cov|kgn_idf_cosine_a1.0|KURE-v1 | 0.8489 | 0.282 |  |
| topic_cov|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.8203 | 0.33 |  |
| topic_cov|kgn_jaccard_a0.1|KURE-v1 | 0.8622 | 0.191 |  |
| topic_cov|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.8479 | 0.268 |  |
| topic_cov|kgn_jaccard_a0.3|KURE-v1 | 0.8572 | 0.274 |  |
| topic_cov|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.8628 | 0.369 |  |
| topic_cov|kgn_jaccard_a0.5|KURE-v1 | 0.8463 | 0.235 |  |
| topic_cov|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8441 | 0.283 |  |
| topic_cov|kgn_jaccard_a0.7|KURE-v1 | 0.8401 | 0.322 |  |
| topic_cov|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.833 | 0.273 |  |
| topic_cov|kgn_jaccard_a1.0|KURE-v1 | 0.8385 | 0.188 |  |
| topic_cov|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.831 | 0.29 |  |
| topic_cov|kgn_overlap_a0.1|KURE-v1 | 0.8522 | 0.347 |  |
| topic_cov|kgn_overlap_a0.1|ko-sroberta-multitask | 0.8761 | 0.272 |  |
| topic_cov|kgn_overlap_a0.3|KURE-v1 | 0.8333 | 0.26 |  |
| topic_cov|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8498 | 0.393 |  |
| topic_cov|kgn_overlap_a0.5|KURE-v1 | 0.8364 | 0.229 |  |
| topic_cov|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8339 | 0.258 |  |
| topic_cov|kgn_overlap_a0.7|KURE-v1 | 0.8468 | 0.252 |  |
| topic_cov|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8277 | 0.283 |  |
| topic_cov|kgn_overlap_a1.0|KURE-v1 | 0.8193 | 0.134 |  |
| topic_cov|kgn_overlap_a1.0|ko-sroberta-multitask | 0.8001 | 0.314 |  |
| topic_cov|knn|KURE-v1 | 0.8336 | 0.257 |  |
| topic_cov|knn|ko-sroberta-multitask | 0.8604 | 0.294 |  |
| topic_cov|snn|KURE-v1 | 0.81 | 0.22 |  |
| topic_cov|snn|ko-sroberta-multitask | 0.8126 | 0.322 |  |
| topic_js|kgn_adamic_adar_a0.1|KURE-v1 | 0.8225 | 0.279 |  |
| topic_js|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.8035 | 0.24 |  |
| topic_js|kgn_adamic_adar_a0.3|KURE-v1 | 0.8063 | 0.281 |  |
| topic_js|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.7883 | 0.258 |  |
| topic_js|kgn_adamic_adar_a0.5|KURE-v1 | 0.8071 | 0.251 |  |
| topic_js|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.7759 | 0.275 |  |
| topic_js|kgn_adamic_adar_a0.7|KURE-v1 | 0.8019 | 0.245 |  |
| topic_js|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.7935 | 0.285 |  |
| topic_js|kgn_adamic_adar_a1.0|KURE-v1 | 0.8064 | 0.204 |  |
| topic_js|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.8112 | 0.23 |  |
| topic_js|kgn_idf_cosine_a0.1|KURE-v1 | 0.8159 | 0.257 |  |
| topic_js|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.7908 | 0.272 |  |
| topic_js|kgn_idf_cosine_a0.3|KURE-v1 | 0.8052 | 0.271 |  |
| topic_js|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8079 | 0.252 |  |
| topic_js|kgn_idf_cosine_a0.5|KURE-v1 | 0.8211 | 0.274 |  |
| topic_js|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.822 | 0.272 |  |
| topic_js|kgn_idf_cosine_a0.7|KURE-v1 | 0.8114 | 0.292 |  |
| topic_js|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8058 | 0.3 |  |
| topic_js|kgn_idf_cosine_a1.0|KURE-v1 | 0.8014 | 0.282 |  |
| topic_js|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.7921 | 0.312 |  |
| topic_js|kgn_jaccard_a0.1|KURE-v1 | 0.8159 | 0.246 |  |
| topic_js|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.7871 | 0.241 |  |
| topic_js|kgn_jaccard_a0.3|KURE-v1 | 0.8005 | 0.242 |  |
| topic_js|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.801 | 0.265 |  |
| topic_js|kgn_jaccard_a0.5|KURE-v1 | 0.8119 | 0.256 |  |
| topic_js|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8111 | 0.303 |  |
| topic_js|kgn_jaccard_a0.7|KURE-v1 | 0.8097 | 0.279 |  |
| topic_js|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8158 | 0.331 |  |
| topic_js|kgn_jaccard_a1.0|KURE-v1 | 0.8146 | 0.272 |  |
| topic_js|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.7946 | 0.328 |  |
| topic_js|kgn_overlap_a0.1|KURE-v1 | 0.8094 | 0.258 |  |
| topic_js|kgn_overlap_a0.1|ko-sroberta-multitask | 0.8012 | 0.236 |  |
| topic_js|kgn_overlap_a0.3|KURE-v1 | 0.82 | 0.309 |  |
| topic_js|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8203 | 0.32 |  |
| topic_js|kgn_overlap_a0.5|KURE-v1 | 0.8147 | 0.322 |  |
| topic_js|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8198 | 0.3 |  |
| topic_js|kgn_overlap_a0.7|KURE-v1 | 0.8175 | 0.328 |  |
| topic_js|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8051 | 0.338 |  |
| topic_js|kgn_overlap_a1.0|KURE-v1 | 0.8122 | 0.311 |  |
| topic_js|kgn_overlap_a1.0|ko-sroberta-multitask | 0.8005 | 0.384 |  |
| topic_js|knn|KURE-v1 | 0.8032 | 0.282 |  |
| topic_js|knn|ko-sroberta-multitask | 0.8113 | 0.262 |  |
| topic_js|snn|KURE-v1 | 0.7609 | 0.246 |  |
| topic_js|snn|ko-sroberta-multitask | 0.7369 | 0.306 |  |
| triple_recall | 0.3234 | 0.539 |  |
