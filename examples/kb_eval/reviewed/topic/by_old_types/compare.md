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
| 이슈 정리|ko-sroberta-multitask | snn | 15 | 0.6524 | 0.7237 | 0.0826 | 8.76 |
| 이슈 정리|ko-sroberta-multitask | kgn_overlap_a1.0 | 12 | 0.8886 | 0.8417 | 0.1011 | 8.32 |
| 이슈 정리|ko-sroberta-multitask | kgn_overlap_a0.5 | 12 | 0.936 | 0.846 | 0.1018 | 8.31 |
| 이슈 정리|ko-sroberta-multitask | kgn_overlap_a0.3 | 12 | 0.9599 | 0.8417 | 0.1017 | 8.28 |
| 이슈 정리|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 12 | 0.9295 | 0.8432 | 0.102 | 8.26 |
| 이슈 정리|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 12 | 0.9477 | 0.8331 | 0.101 | 8.25 |
| 이슈 정리|ko-sroberta-multitask | kgn_jaccard_a1.0 | 12 | 0.9349 | 0.8345 | 0.1017 | 8.21 |
| 이슈 정리|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 12 | 0.976 | 0.8331 | 0.1027 | 8.11 |
| 이슈 정리|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 12 | 0.9823 | 0.8273 | 0.1037 | 7.98 |
| 이슈 정리|ko-sroberta-multitask | kgn_jaccard_a0.5 | 12 | 0.9651 | 0.8072 | 0.1013 | 7.97 |
| 이슈 정리|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 12 | 0.9764 | 0.8216 | 0.1037 | 7.93 |
| 이슈 정리|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 12 | 0.9871 | 0.8259 | 0.1043 | 7.92 |
| 이슈 정리|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 11 | 0.9615 | 0.8144 | 0.1038 | 7.85 |
| 이슈 정리|ko-sroberta-multitask | kgn_jaccard_a0.7 | 12 | 0.9515 | 0.8331 | 0.1064 | 7.83 |
| 이슈 정리|ko-sroberta-multitask | kgn_overlap_a0.1 | 12 | 0.9865 | 0.8014 | 0.1026 | 7.81 |
| 이슈 정리|ko-sroberta-multitask | kgn_jaccard_a0.1 | 12 | 0.992 | 0.8014 | 0.103 | 7.78 |
| 이슈 정리|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 12 | 0.9917 | 0.8014 | 0.103 | 7.78 |
| 이슈 정리|ko-sroberta-multitask | kgn_jaccard_a0.3 | 12 | 0.9781 | 0.7971 | 0.103 | 7.74 |
| 이슈 정리|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 12 | 0.9923 | 0.8086 | 0.1049 | 7.71 |
| 이슈 정리|ko-sroberta-multitask | kgn_overlap_a0.7 | 10 | 0.9161 | 0.8647 | 0.1146 | 7.55 |
| 이슈 정리|ko-sroberta-multitask | knn | 11 | 1.0 | 0.7986 | 0.1064 | 7.5 |
| 이슈 정리|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 11 | 0.9969 | 0.7986 | 0.1064 | 7.5 |
| 이슈 제언|ko-sroberta-multitask | snn | 22 | 0.6406 | 0.8007 | 0.0575 | 13.94 |
| 이슈 제언|ko-sroberta-multitask | kgn_jaccard_a1.0 | 18 | 0.9263 | 0.8627 | 0.0699 | 12.34 |
| 이슈 제언|ko-sroberta-multitask | kgn_overlap_a1.0 | 17 | 0.8582 | 0.8676 | 0.0705 | 12.31 |
| 이슈 제언|ko-sroberta-multitask | kgn_jaccard_a0.1 | 18 | 0.9921 | 0.8292 | 0.0687 | 12.07 |
| 이슈 제언|ko-sroberta-multitask | kgn_overlap_a0.5 | 18 | 0.923 | 0.8505 | 0.0744 | 11.43 |
| 이슈 제언|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 16 | 0.9203 | 0.8824 | 0.0782 | 11.28 |
| 이슈 제언|ko-sroberta-multitask | kgn_overlap_a0.3 | 17 | 0.9531 | 0.8693 | 0.0781 | 11.14 |
| 이슈 제언|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 17 | 0.9425 | 0.8693 | 0.0781 | 11.14 |
| 이슈 제언|ko-sroberta-multitask | kgn_jaccard_a0.7 | 17 | 0.9478 | 0.8652 | 0.0785 | 11.02 |
| 이슈 제언|ko-sroberta-multitask | kgn_overlap_a0.7 | 16 | 0.8952 | 0.8693 | 0.0802 | 10.84 |
| 이슈 제언|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 16 | 0.9908 | 0.857 | 0.079 | 10.84 |
| 이슈 제언|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 15 | 0.9583 | 0.8619 | 0.084 | 10.26 |
| 이슈 제언|ko-sroberta-multitask | kgn_jaccard_a0.5 | 15 | 0.9616 | 0.8578 | 0.085 | 10.09 |
| 이슈 제언|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 15 | 0.97 | 0.8472 | 0.0841 | 10.07 |
| 이슈 제언|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 15 | 0.991 | 0.8603 | 0.086 | 10.0 |
| 이슈 제언|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 15 | 0.9972 | 0.848 | 0.0858 | 9.89 |
| 이슈 제언|ko-sroberta-multitask | knn | 15 | 1.0 | 0.8448 | 0.087 | 9.71 |
| 이슈 제언|ko-sroberta-multitask | kgn_jaccard_a0.3 | 14 | 0.9757 | 0.8693 | 0.0901 | 9.65 |
| 이슈 제언|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 14 | 0.9789 | 0.8693 | 0.0903 | 9.63 |
| 이슈 제언|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 14 | 0.9729 | 0.8668 | 0.0921 | 9.41 |
| 이슈 제언|ko-sroberta-multitask | kgn_overlap_a0.1 | 14 | 0.9836 | 0.8644 | 0.0926 | 9.33 |
| 이슈 제언|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 14 | 0.985 | 0.8578 | 0.0926 | 9.26 |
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
| 이슈 정리|KURE-v1 | kgn_idf_cosine_a1.0 | 12 | 0.9409 | 0.8935 | 0.0961 | 9.3 |
| 이슈 정리|KURE-v1 | kgn_jaccard_a1.0 | 12 | 0.9443 | 0.895 | 0.0973 | 9.2 |
| 이슈 정리|KURE-v1 | kgn_overlap_a0.7 | 12 | 0.9314 | 0.8921 | 0.0976 | 9.14 |
| 이슈 정리|KURE-v1 | snn | 14 | 0.655 | 0.8216 | 0.0907 | 9.06 |
| 이슈 정리|KURE-v1 | kgn_overlap_a0.3 | 12 | 0.9644 | 0.8777 | 0.0973 | 9.02 |
| 이슈 정리|KURE-v1 | kgn_jaccard_a0.7 | 11 | 0.9587 | 0.9252 | 0.1098 | 8.43 |
| 이슈 정리|KURE-v1 | kgn_overlap_a0.5 | 11 | 0.9462 | 0.8906 | 0.1061 | 8.39 |
| 이슈 정리|KURE-v1 | kgn_jaccard_a0.5 | 11 | 0.9692 | 0.9209 | 0.11 | 8.37 |
| 이슈 정리|KURE-v1 | kgn_idf_cosine_a0.7 | 11 | 0.9554 | 0.8806 | 0.1065 | 8.27 |
| 이슈 정리|KURE-v1 | kgn_adamic_adar_a0.5 | 12 | 0.9873 | 0.8705 | 0.1053 | 8.27 |
| 이슈 정리|KURE-v1 | kgn_idf_cosine_a0.5 | 11 | 0.9662 | 0.8705 | 0.1064 | 8.18 |
| 이슈 정리|KURE-v1 | kgn_adamic_adar_a0.1 | 11 | 0.9968 | 0.8633 | 0.1057 | 8.17 |
| 이슈 정리|KURE-v1 | kgn_jaccard_a0.3 | 12 | 0.9802 | 0.8432 | 0.1033 | 8.16 |
| 이슈 정리|KURE-v1 | kgn_overlap_a1.0 | 11 | 0.9107 | 0.9065 | 0.1112 | 8.15 |
| 이슈 정리|KURE-v1 | knn | 11 | 1.0 | 0.859 | 0.1055 | 8.14 |
| 이슈 정리|KURE-v1 | kgn_overlap_a0.1 | 11 | 0.9866 | 0.8417 | 0.1065 | 7.91 |
| 이슈 정리|KURE-v1 | kgn_jaccard_a0.1 | 12 | 0.9926 | 0.8273 | 0.1048 | 7.89 |
| 이슈 정리|KURE-v1 | kgn_adamic_adar_a1.0 | 10 | 0.9762 | 0.9309 | 0.1254 | 7.42 |
| 이슈 정리|KURE-v1 | kgn_adamic_adar_a0.7 | 10 | 0.9825 | 0.9281 | 0.1257 | 7.38 |
| 이슈 정리|KURE-v1 | kgn_idf_cosine_a0.1 | 11 | 0.9918 | 0.8388 | 0.115 | 7.3 |
| 이슈 정리|KURE-v1 | kgn_adamic_adar_a0.3 | 10 | 0.9916 | 0.9209 | 0.1261 | 7.3 |
| 이슈 정리|KURE-v1 | kgn_idf_cosine_a0.3 | 11 | 0.9784 | 0.8432 | 0.1172 | 7.19 |
| 이슈 제언|KURE-v1 | snn | 26 | 0.6564 | 0.875 | 0.0537 | 16.28 |
| 이슈 제언|KURE-v1 | kgn_overlap_a1.0 | 21 | 0.8777 | 0.8889 | 0.0617 | 14.41 |
| 이슈 제언|KURE-v1 | kgn_overlap_a0.7 | 20 | 0.902 | 0.9052 | 0.0637 | 14.22 |
| 이슈 제언|KURE-v1 | kgn_overlap_a0.5 | 20 | 0.9257 | 0.924 | 0.0655 | 14.12 |
| 이슈 제언|KURE-v1 | kgn_jaccard_a1.0 | 20 | 0.9276 | 0.9232 | 0.0659 | 14.0 |
| 이슈 제언|KURE-v1 | kgn_idf_cosine_a0.7 | 20 | 0.9443 | 0.9183 | 0.0657 | 13.97 |
| 이슈 제언|KURE-v1 | kgn_idf_cosine_a0.5 | 20 | 0.9588 | 0.9167 | 0.0675 | 13.57 |
| 이슈 제언|KURE-v1 | kgn_jaccard_a0.5 | 20 | 0.9617 | 0.9126 | 0.0676 | 13.5 |
| 이슈 제언|KURE-v1 | kgn_adamic_adar_a1.0 | 19 | 0.9711 | 0.9208 | 0.0709 | 12.98 |
| 이슈 제언|KURE-v1 | kgn_idf_cosine_a1.0 | 19 | 0.9236 | 0.9224 | 0.0715 | 12.9 |
| 이슈 제언|KURE-v1 | kgn_idf_cosine_a0.3 | 19 | 0.9744 | 0.9118 | 0.0715 | 12.75 |
| 이슈 제언|KURE-v1 | kgn_overlap_a0.3 | 19 | 0.9532 | 0.9224 | 0.0728 | 12.67 |
| 이슈 제언|KURE-v1 | kgn_idf_cosine_a0.1 | 18 | 0.9904 | 0.9191 | 0.0727 | 12.64 |
| 이슈 제언|KURE-v1 | kgn_overlap_a0.1 | 19 | 0.9832 | 0.9118 | 0.0729 | 12.5 |
| 이슈 제언|KURE-v1 | kgn_jaccard_a0.3 | 19 | 0.9763 | 0.9077 | 0.0727 | 12.48 |
| 이슈 제언|KURE-v1 | kgn_jaccard_a0.7 | 19 | 0.9474 | 0.9142 | 0.0738 | 12.39 |
| 이슈 제언|KURE-v1 | kgn_jaccard_a0.1 | 17 | 0.992 | 0.9175 | 0.075 | 12.24 |
| 이슈 제언|KURE-v1 | kgn_adamic_adar_a0.3 | 18 | 0.9903 | 0.9199 | 0.0765 | 12.02 |
| 이슈 제언|KURE-v1 | kgn_adamic_adar_a0.7 | 18 | 0.9798 | 0.9265 | 0.0771 | 12.02 |
| 이슈 제언|KURE-v1 | knn | 18 | 1.0 | 0.9208 | 0.0777 | 11.86 |
| 이슈 제언|KURE-v1 | kgn_adamic_adar_a0.5 | 17 | 0.9848 | 0.9158 | 0.0783 | 11.7 |
| 이슈 제언|KURE-v1 | kgn_adamic_adar_a0.1 | 17 | 0.9966 | 0.9191 | 0.0794 | 11.58 |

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
| topic_cov|kgn_adamic_adar_a0.1|KURE-v1 | 0.8453 | 0.22 |  |
| topic_cov|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.8642 | 0.251 |  |
| topic_cov|kgn_adamic_adar_a0.3|KURE-v1 | 0.839 | 0.194 |  |
| topic_cov|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.8514 | 0.313 |  |
| topic_cov|kgn_adamic_adar_a0.5|KURE-v1 | 0.8652 | 0.281 |  |
| topic_cov|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.8496 | 0.223 |  |
| topic_cov|kgn_adamic_adar_a0.7|KURE-v1 | 0.8311 | 0.201 |  |
| topic_cov|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.8455 | 0.264 |  |
| topic_cov|kgn_adamic_adar_a1.0|KURE-v1 | 0.8374 | 0.224 |  |
| topic_cov|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.8781 | 0.199 |  |
| topic_cov|kgn_idf_cosine_a0.1|KURE-v1 | 0.8426 | 0.235 |  |
| topic_cov|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.8528 | 0.271 |  |
| topic_cov|kgn_idf_cosine_a0.3|KURE-v1 | 0.8597 | 0.284 |  |
| topic_cov|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.848 | 0.184 |  |
| topic_cov|kgn_idf_cosine_a0.5|KURE-v1 | 0.8494 | 0.195 |  |
| topic_cov|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.8563 | 0.129 |  |
| topic_cov|kgn_idf_cosine_a0.7|KURE-v1 | 0.8473 | 0.186 |  |
| topic_cov|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8193 | 0.223 |  |
| topic_cov|kgn_idf_cosine_a1.0|KURE-v1 | 0.8467 | 0.267 |  |
| topic_cov|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.8247 | 0.333 |  |
| topic_cov|kgn_jaccard_a0.1|KURE-v1 | 0.8628 | 0.272 |  |
| topic_cov|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.8537 | 0.279 |  |
| topic_cov|kgn_jaccard_a0.3|KURE-v1 | 0.8628 | 0.335 |  |
| topic_cov|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.846 | 0.221 |  |
| topic_cov|kgn_jaccard_a0.5|KURE-v1 | 0.8457 | 0.225 |  |
| topic_cov|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8325 | 0.183 |  |
| topic_cov|kgn_jaccard_a0.7|KURE-v1 | 0.8438 | 0.271 |  |
| topic_cov|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8326 | 0.21 |  |
| topic_cov|kgn_jaccard_a1.0|KURE-v1 | 0.8478 | 0.195 |  |
| topic_cov|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.8187 | 0.299 |  |
| topic_cov|kgn_overlap_a0.1|KURE-v1 | 0.8413 | 0.245 |  |
| topic_cov|kgn_overlap_a0.1|ko-sroberta-multitask | 0.8645 | 0.209 |  |
| topic_cov|kgn_overlap_a0.3|KURE-v1 | 0.8333 | 0.267 |  |
| topic_cov|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8383 | 0.267 |  |
| topic_cov|kgn_overlap_a0.5|KURE-v1 | 0.8385 | 0.187 |  |
| topic_cov|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8262 | 0.178 |  |
| topic_cov|kgn_overlap_a0.7|KURE-v1 | 0.8421 | 0.185 |  |
| topic_cov|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8313 | 0.346 |  |
| topic_cov|kgn_overlap_a1.0|KURE-v1 | 0.8352 | 0.204 |  |
| topic_cov|kgn_overlap_a1.0|ko-sroberta-multitask | 0.806 | 0.303 |  |
| topic_cov|knn|KURE-v1 | 0.836 | 0.22 |  |
| topic_cov|knn|ko-sroberta-multitask | 0.8681 | 0.225 |  |
| topic_cov|snn|KURE-v1 | 0.8434 | 0.374 |  |
| topic_cov|snn|ko-sroberta-multitask | 0.8206 | 0.336 |  |
| topic_js|kgn_adamic_adar_a0.1|KURE-v1 | 0.8259 | 0.278 |  |
| topic_js|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.8087 | 0.188 |  |
| topic_js|kgn_adamic_adar_a0.3|KURE-v1 | 0.8105 | 0.288 |  |
| topic_js|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.7906 | 0.21 |  |
| topic_js|kgn_adamic_adar_a0.5|KURE-v1 | 0.8112 | 0.273 |  |
| topic_js|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.7857 | 0.227 |  |
| topic_js|kgn_adamic_adar_a0.7|KURE-v1 | 0.8081 | 0.25 |  |
| topic_js|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.7968 | 0.255 |  |
| topic_js|kgn_adamic_adar_a1.0|KURE-v1 | 0.8098 | 0.205 |  |
| topic_js|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.8128 | 0.206 |  |
| topic_js|kgn_idf_cosine_a0.1|KURE-v1 | 0.8153 | 0.264 |  |
| topic_js|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.8 | 0.232 |  |
| topic_js|kgn_idf_cosine_a0.3|KURE-v1 | 0.8079 | 0.272 |  |
| topic_js|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8082 | 0.189 |  |
| topic_js|kgn_idf_cosine_a0.5|KURE-v1 | 0.8237 | 0.273 |  |
| topic_js|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.8255 | 0.244 |  |
| topic_js|kgn_idf_cosine_a0.7|KURE-v1 | 0.8167 | 0.281 |  |
| topic_js|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.807 | 0.256 |  |
| topic_js|kgn_idf_cosine_a1.0|KURE-v1 | 0.8002 | 0.313 |  |
| topic_js|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.7918 | 0.325 |  |
| topic_js|kgn_jaccard_a0.1|KURE-v1 | 0.8168 | 0.273 |  |
| topic_js|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.7971 | 0.208 |  |
| topic_js|kgn_jaccard_a0.3|KURE-v1 | 0.8031 | 0.276 |  |
| topic_js|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.8042 | 0.23 |  |
| topic_js|kgn_jaccard_a0.5|KURE-v1 | 0.8168 | 0.27 |  |
| topic_js|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8144 | 0.271 |  |
| topic_js|kgn_jaccard_a0.7|KURE-v1 | 0.8127 | 0.278 |  |
| topic_js|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8165 | 0.278 |  |
| topic_js|kgn_jaccard_a1.0|KURE-v1 | 0.8191 | 0.282 |  |
| topic_js|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.7961 | 0.306 |  |
| topic_js|kgn_overlap_a0.1|KURE-v1 | 0.8113 | 0.252 |  |
| topic_js|kgn_overlap_a0.1|ko-sroberta-multitask | 0.808 | 0.21 |  |
| topic_js|kgn_overlap_a0.3|KURE-v1 | 0.8192 | 0.318 |  |
| topic_js|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8248 | 0.283 |  |
| topic_js|kgn_overlap_a0.5|KURE-v1 | 0.8197 | 0.309 |  |
| topic_js|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8173 | 0.257 |  |
| topic_js|kgn_overlap_a0.7|KURE-v1 | 0.8172 | 0.31 |  |
| topic_js|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8094 | 0.343 |  |
| topic_js|kgn_overlap_a1.0|KURE-v1 | 0.8169 | 0.277 |  |
| topic_js|kgn_overlap_a1.0|ko-sroberta-multitask | 0.797 | 0.37 |  |
| topic_js|knn|KURE-v1 | 0.8072 | 0.283 |  |
| topic_js|knn|ko-sroberta-multitask | 0.8189 | 0.178 |  |
| topic_js|snn|KURE-v1 | 0.7714 | 0.264 |  |
| topic_js|snn|ko-sroberta-multitask | 0.7446 | 0.293 |  |
| triple_recall | 0.3234 | 0.539 |  |
