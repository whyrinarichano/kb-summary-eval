# 요약 포함량 측정 방법 비교 (보고서 135건, 문장 7544개)

트리플: 문장당 평균 4.03개, 트리플 없는 문장 1개

## 주제 클러스터 품질 (유형 | 인코더)

| 그룹 | 방법 | 주제 수 | kNN 이웃 유지 | 판정 짝 같은 주제 | 우연 | lift |
|---|---|---|---|---|---|---|
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.7 | 23 | 0.5302 | 0.6987 | 0.0561 | 12.46 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 23 | 0.5524 | 0.6576 | 0.0539 | 12.19 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a1.0 | 23 | 0.3538 | 0.7239 | 0.0611 | 11.85 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a1.0 | 23 | 0.5725 | 0.6007 | 0.0544 | 11.04 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 19 | 0.6604 | 0.632 | 0.0631 | 10.02 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.7 | 19 | 0.6779 | 0.6147 | 0.0624 | 9.86 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.5 | 19 | 0.6456 | 0.6805 | 0.0705 | 9.66 |
| 정기 시황|ko-sroberta-multitask | snn | 31 | 0.6315 | 0.3666 | 0.0428 | 8.56 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 17 | 0.7544 | 0.5844 | 0.0748 | 7.81 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.5 | 17 | 0.7674 | 0.5424 | 0.0695 | 7.8 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.3 | 17 | 0.7878 | 0.5345 | 0.0729 | 7.33 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 18 | 0.8604 | 0.4911 | 0.0713 | 6.89 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 22 | 0.995 | 0.3871 | 0.0586 | 6.61 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.3 | 17 | 0.8662 | 0.4753 | 0.0737 | 6.45 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 20 | 0.951 | 0.424 | 0.0659 | 6.43 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 22 | 0.9656 | 0.4114 | 0.0641 | 6.42 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 19 | 0.9852 | 0.4146 | 0.0669 | 6.2 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.1 | 18 | 0.9589 | 0.4417 | 0.0724 | 6.1 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.1 | 20 | 0.9356 | 0.4146 | 0.0685 | 6.05 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 19 | 0.9578 | 0.4356 | 0.0725 | 6.01 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 19 | 0.975 | 0.4174 | 0.0716 | 5.83 |
| 정기 시황|ko-sroberta-multitask | knn | 18 | 1.0 | 0.4268 | 0.0808 | 5.28 |
| 이슈|ko-sroberta-multitask | snn | 24 | 0.6357 | 0.7509 | 0.0617 | 12.18 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a1.0 | 20 | 0.8345 | 0.8702 | 0.0716 | 12.15 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 20 | 0.9474 | 0.8134 | 0.0686 | 11.85 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 19 | 0.9782 | 0.7775 | 0.0665 | 11.69 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.3 | 19 | 0.9721 | 0.7895 | 0.0688 | 11.47 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.5 | 19 | 0.9553 | 0.8082 | 0.0725 | 11.15 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 18 | 0.9841 | 0.7837 | 0.0711 | 11.03 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.1 | 18 | 0.9803 | 0.7718 | 0.0708 | 10.91 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.1 | 18 | 0.9897 | 0.7931 | 0.0736 | 10.78 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 18 | 0.9879 | 0.765 | 0.0709 | 10.78 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 18 | 0.9706 | 0.7728 | 0.0717 | 10.78 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 18 | 0.9669 | 0.8004 | 0.0743 | 10.77 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 17 | 0.9298 | 0.826 | 0.0771 | 10.71 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 18 | 0.9031 | 0.8348 | 0.0782 | 10.68 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.5 | 17 | 0.909 | 0.8197 | 0.077 | 10.65 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a1.0 | 18 | 0.9174 | 0.8312 | 0.0782 | 10.63 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.7 | 17 | 0.9394 | 0.8249 | 0.0783 | 10.54 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 18 | 0.9903 | 0.7827 | 0.0743 | 10.54 |
| 이슈|ko-sroberta-multitask | knn | 17 | 1.0 | 0.7895 | 0.0761 | 10.38 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.7 | 18 | 0.8786 | 0.8504 | 0.0825 | 10.31 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.3 | 17 | 0.9433 | 0.8088 | 0.0793 | 10.2 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 17 | 0.9966 | 0.7916 | 0.0778 | 10.17 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a1.0 | 24 | 0.5935 | 0.695 | 0.0571 | 12.18 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.7 | 24 | 0.5942 | 0.7253 | 0.0606 | 11.96 |
| 정기 시황|KURE-v1 | kgn_overlap_a1.0 | 24 | 0.3872 | 0.7229 | 0.061 | 11.84 |
| 정기 시황|KURE-v1 | kgn_jaccard_a1.0 | 24 | 0.6112 | 0.7015 | 0.0593 | 11.83 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.7 | 22 | 0.7062 | 0.7122 | 0.0634 | 11.23 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.7 | 21 | 0.686 | 0.7383 | 0.066 | 11.19 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.5 | 22 | 0.6821 | 0.7346 | 0.0691 | 10.64 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.5 | 21 | 0.7767 | 0.6978 | 0.0657 | 10.62 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.3 | 23 | 0.7964 | 0.7257 | 0.0692 | 10.49 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.5 | 21 | 0.7624 | 0.7425 | 0.071 | 10.46 |
| 정기 시황|KURE-v1 | snn | 26 | 0.6349 | 0.5588 | 0.0535 | 10.45 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.3 | 20 | 0.8599 | 0.6539 | 0.0672 | 9.73 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.7 | 20 | 0.9594 | 0.6101 | 0.0642 | 9.5 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.5 | 20 | 0.9708 | 0.6171 | 0.0659 | 9.36 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a1.0 | 19 | 0.9425 | 0.6427 | 0.0691 | 9.3 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.3 | 19 | 0.8512 | 0.695 | 0.0751 | 9.25 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.1 | 19 | 0.9521 | 0.6371 | 0.0697 | 9.14 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.1 | 20 | 0.9289 | 0.611 | 0.0674 | 9.06 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.3 | 19 | 0.9823 | 0.6236 | 0.0693 | 9.0 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.1 | 19 | 0.9493 | 0.6255 | 0.0705 | 8.87 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.1 | 20 | 0.994 | 0.5975 | 0.0693 | 8.62 |
| 정기 시황|KURE-v1 | knn | 19 | 1.0 | 0.5961 | 0.0715 | 8.33 |
| 이슈|KURE-v1 | snn | 27 | 0.6498 | 0.853 | 0.053 | 16.11 |
| 이슈|KURE-v1 | kgn_overlap_a0.7 | 23 | 0.8843 | 0.9265 | 0.0599 | 15.46 |
| 이슈|KURE-v1 | kgn_idf_cosine_a1.0 | 20 | 0.9075 | 0.9328 | 0.0658 | 14.18 |
| 이슈|KURE-v1 | kgn_jaccard_a0.1 | 22 | 0.9904 | 0.902 | 0.0645 | 13.99 |
| 이슈|KURE-v1 | kgn_jaccard_a1.0 | 20 | 0.9194 | 0.9323 | 0.0674 | 13.83 |
| 이슈|KURE-v1 | kgn_jaccard_a0.3 | 20 | 0.973 | 0.9187 | 0.0673 | 13.64 |
| 이슈|KURE-v1 | kgn_overlap_a0.3 | 20 | 0.9442 | 0.9239 | 0.0681 | 13.57 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.3 | 19 | 0.9677 | 0.9203 | 0.0692 | 13.31 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.7 | 20 | 0.9316 | 0.9224 | 0.0694 | 13.29 |
| 이슈|KURE-v1 | kgn_overlap_a0.1 | 20 | 0.9803 | 0.9166 | 0.0691 | 13.27 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.3 | 20 | 0.9906 | 0.913 | 0.0692 | 13.19 |
| 이슈|KURE-v1 | kgn_overlap_a1.0 | 20 | 0.8503 | 0.9359 | 0.0711 | 13.16 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.5 | 20 | 0.9847 | 0.9135 | 0.0696 | 13.13 |
| 이슈|KURE-v1 | kgn_jaccard_a0.5 | 19 | 0.9565 | 0.9203 | 0.0704 | 13.08 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.5 | 20 | 0.9489 | 0.9187 | 0.0705 | 13.03 |
| 이슈|KURE-v1 | kgn_overlap_a0.5 | 19 | 0.9114 | 0.9276 | 0.0729 | 12.72 |
| 이슈|KURE-v1 | kgn_jaccard_a0.7 | 18 | 0.9405 | 0.9203 | 0.0727 | 12.66 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.1 | 20 | 0.9966 | 0.9093 | 0.0724 | 12.56 |
| 이슈|KURE-v1 | kgn_adamic_adar_a1.0 | 18 | 0.9703 | 0.926 | 0.0737 | 12.56 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.7 | 19 | 0.9788 | 0.9224 | 0.0735 | 12.54 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.1 | 19 | 0.9886 | 0.9088 | 0.0727 | 12.49 |
| 이슈|KURE-v1 | knn | 19 | 1.0 | 0.9125 | 0.0754 | 12.11 |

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
| topic_cov|kgn_adamic_adar_a0.1|KURE-v1 | 0.8428 | 0.27 |  |
| topic_cov|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.8537 | 0.329 |  |
| topic_cov|kgn_adamic_adar_a0.3|KURE-v1 | 0.8541 | 0.256 |  |
| topic_cov|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.8633 | 0.281 |  |
| topic_cov|kgn_adamic_adar_a0.5|KURE-v1 | 0.8258 | 0.269 |  |
| topic_cov|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.8697 | 0.285 |  |
| topic_cov|kgn_adamic_adar_a0.7|KURE-v1 | 0.8352 | 0.241 |  |
| topic_cov|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.8488 | 0.265 |  |
| topic_cov|kgn_adamic_adar_a1.0|KURE-v1 | 0.8537 | 0.285 |  |
| topic_cov|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.868 | 0.307 |  |
| topic_cov|kgn_idf_cosine_a0.1|KURE-v1 | 0.8486 | 0.273 |  |
| topic_cov|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.8468 | 0.321 |  |
| topic_cov|kgn_idf_cosine_a0.3|KURE-v1 | 0.8306 | 0.16 |  |
| topic_cov|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8402 | 0.116 |  |
| topic_cov|kgn_idf_cosine_a0.5|KURE-v1 | 0.845 | 0.208 |  |
| topic_cov|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.8495 | 0.223 |  |
| topic_cov|kgn_idf_cosine_a0.7|KURE-v1 | 0.8351 | 0.216 |  |
| topic_cov|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8512 | 0.311 |  |
| topic_cov|kgn_idf_cosine_a1.0|KURE-v1 | 0.8317 | 0.264 |  |
| topic_cov|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.8245 | 0.283 |  |
| topic_cov|kgn_jaccard_a0.1|KURE-v1 | 0.842 | 0.271 |  |
| topic_cov|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.8772 | 0.239 |  |
| topic_cov|kgn_jaccard_a0.3|KURE-v1 | 0.8584 | 0.204 |  |
| topic_cov|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.8696 | 0.198 |  |
| topic_cov|kgn_jaccard_a0.5|KURE-v1 | 0.8461 | 0.207 |  |
| topic_cov|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8637 | 0.3 |  |
| topic_cov|kgn_jaccard_a0.7|KURE-v1 | 0.832 | 0.232 |  |
| topic_cov|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8444 | 0.241 |  |
| topic_cov|kgn_jaccard_a1.0|KURE-v1 | 0.8449 | 0.229 |  |
| topic_cov|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.8377 | 0.338 |  |
| topic_cov|kgn_overlap_a0.1|KURE-v1 | 0.8499 | 0.256 |  |
| topic_cov|kgn_overlap_a0.1|ko-sroberta-multitask | 0.8528 | 0.315 |  |
| topic_cov|kgn_overlap_a0.3|KURE-v1 | 0.8322 | 0.185 |  |
| topic_cov|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8584 | 0.271 |  |
| topic_cov|kgn_overlap_a0.5|KURE-v1 | 0.8509 | 0.201 |  |
| topic_cov|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8325 | 0.266 |  |
| topic_cov|kgn_overlap_a0.7|KURE-v1 | 0.8202 | 0.277 |  |
| topic_cov|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8385 | 0.297 |  |
| topic_cov|kgn_overlap_a1.0|KURE-v1 | 0.8305 | 0.177 |  |
| topic_cov|kgn_overlap_a1.0|ko-sroberta-multitask | 0.8128 | 0.148 |  |
| topic_cov|knn|KURE-v1 | 0.8336 | 0.257 |  |
| topic_cov|knn|ko-sroberta-multitask | 0.8604 | 0.294 |  |
| topic_cov|snn|KURE-v1 | 0.81 | 0.22 |  |
| topic_cov|snn|ko-sroberta-multitask | 0.8126 | 0.322 |  |
| topic_js|kgn_adamic_adar_a0.1|KURE-v1 | 0.7996 | 0.285 |  |
| topic_js|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.7807 | 0.256 |  |
| topic_js|kgn_adamic_adar_a0.3|KURE-v1 | 0.8078 | 0.277 |  |
| topic_js|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.7929 | 0.289 |  |
| topic_js|kgn_adamic_adar_a0.5|KURE-v1 | 0.797 | 0.283 |  |
| topic_js|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.8007 | 0.311 |  |
| topic_js|kgn_adamic_adar_a0.7|KURE-v1 | 0.8012 | 0.273 |  |
| topic_js|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.7821 | 0.29 |  |
| topic_js|kgn_adamic_adar_a1.0|KURE-v1 | 0.8087 | 0.264 |  |
| topic_js|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.7921 | 0.226 |  |
| topic_js|kgn_idf_cosine_a0.1|KURE-v1 | 0.8096 | 0.266 |  |
| topic_js|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.7919 | 0.324 |  |
| topic_js|kgn_idf_cosine_a0.3|KURE-v1 | 0.8216 | 0.309 |  |
| topic_js|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8009 | 0.222 |  |
| topic_js|kgn_idf_cosine_a0.5|KURE-v1 | 0.8234 | 0.322 |  |
| topic_js|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.8181 | 0.352 |  |
| topic_js|kgn_idf_cosine_a0.7|KURE-v1 | 0.8166 | 0.328 |  |
| topic_js|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8137 | 0.342 |  |
| topic_js|kgn_idf_cosine_a1.0|KURE-v1 | 0.8047 | 0.343 |  |
| topic_js|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.794 | 0.355 |  |
| topic_js|kgn_jaccard_a0.1|KURE-v1 | 0.8088 | 0.242 |  |
| topic_js|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.8117 | 0.248 |  |
| topic_js|kgn_jaccard_a0.3|KURE-v1 | 0.8105 | 0.309 |  |
| topic_js|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.8098 | 0.287 |  |
| topic_js|kgn_jaccard_a0.5|KURE-v1 | 0.8126 | 0.295 |  |
| topic_js|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8124 | 0.285 |  |
| topic_js|kgn_jaccard_a0.7|KURE-v1 | 0.811 | 0.334 |  |
| topic_js|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8047 | 0.324 |  |
| topic_js|kgn_jaccard_a1.0|KURE-v1 | 0.8144 | 0.326 |  |
| topic_js|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.7971 | 0.386 |  |
| topic_js|kgn_overlap_a0.1|KURE-v1 | 0.8 | 0.264 |  |
| topic_js|kgn_overlap_a0.1|ko-sroberta-multitask | 0.7892 | 0.278 |  |
| topic_js|kgn_overlap_a0.3|KURE-v1 | 0.8195 | 0.333 |  |
| topic_js|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8117 | 0.313 |  |
| topic_js|kgn_overlap_a0.5|KURE-v1 | 0.8289 | 0.327 |  |
| topic_js|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8234 | 0.374 |  |
| topic_js|kgn_overlap_a0.7|KURE-v1 | 0.8145 | 0.337 |  |
| topic_js|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8096 | 0.369 |  |
| topic_js|kgn_overlap_a1.0|KURE-v1 | 0.8181 | 0.311 |  |
| topic_js|kgn_overlap_a1.0|ko-sroberta-multitask | 0.8168 | 0.353 |  |
| topic_js|knn|KURE-v1 | 0.8032 | 0.282 |  |
| topic_js|knn|ko-sroberta-multitask | 0.8113 | 0.262 |  |
| topic_js|snn|KURE-v1 | 0.7609 | 0.246 |  |
| topic_js|snn|ko-sroberta-multitask | 0.7369 | 0.306 |  |
| triple_recall | 0.422 | 0.651 |  |
