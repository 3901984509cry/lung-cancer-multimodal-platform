# Derived from Whywwwzzzg/STNHCL, Apache-2.0.
# Upstream commit: ae5e6af89c9930f888388310827f38ea0892412e
# Modified 2026-11-30: extracted inference classes and gram_matrix only;
# removed unrelated losses, discriminators, imports and print-option side effect.
# Class/function bodies retained from upstream. Supports batch size 1 only.
import torch
import torch.nn as nn
from torch.nn.parameter import Parameter

MAX = 10000000000

def gram_matrix(tensor,device):
  b, d, h, w=tensor.size()
  gram=torch.zeros((b,d,d),device=device)
  for i in range(b):
      tem = tensor[i].view(d, h * w)
      gram[i]=torch.mm(tem, tem.t())
  return gram/MAX


class ResnetGenerator(nn.Module):
    def __init__(self, input_nc, output_nc, ngf=64, n_blocks=6, img_size=256):
        assert(n_blocks >= 0)
        super(ResnetGenerator, self).__init__()
        self.input_nc = input_nc
        self.output_nc = output_nc
        self.ngf = ngf
        self.n_blocks = n_blocks
        self.img_size = img_size

        DownBlock = []
        DownBlock += [nn.ReflectionPad2d(3),
                      nn.Conv2d(input_nc, ngf, kernel_size=7, stride=1, padding=0, bias=False),
                      nn.InstanceNorm2d(ngf),
                      nn.ReLU(True)]

        # Down-Sampling
        n_downsampling = 2
        for i in range(n_downsampling):
            mult = 2**i
            DownBlock += [nn.ReflectionPad2d(1),
                          nn.Conv2d(ngf * mult, ngf * mult * 2, kernel_size=3, stride=2, padding=0, bias=False),
                          nn.InstanceNorm2d(ngf * mult * 2),
                          nn.ReLU(True)]

        # Down-Sampling Bottleneck
        mult = 2**n_downsampling

        for i in range(8):
            setattr(self, 'Block' + str(i+1), ResnetGramGANBlock(ngf * mult, use_bias=False))

        # Up-Sampling
        UpBlock2 = []
        for i in range(n_downsampling):
            mult = 2**(n_downsampling - i)
            UpBlock2 += [nn.Upsample(scale_factor=2, mode='nearest'),
                         nn.ReflectionPad2d(1),
                         nn.Conv2d(ngf * mult, int(ngf * mult / 2), kernel_size=3, stride=1, padding=0, bias=False),
                         ILN(int(ngf * mult / 2)),
                         nn.ReLU(True)]

        UpBlock2 += [nn.ReflectionPad2d(3),
                     nn.Conv2d(ngf, output_nc, kernel_size=7, stride=1, padding=0, bias=False),
                     nn.Tanh()]

        self.DownBlock = nn.Sequential(*DownBlock)
        self.UpBlock2 = nn.Sequential(*UpBlock2)


    def forward(self, input, label_target=None, device=None, layers=[0,1,2,3,4,5,6,7],layers2=[0,1,2,4] ,encode_only=False):
        if not encode_only:
            x0 = self.DownBlock(input)
            x1, S1, L1 = getattr(self, 'Block1')(x0, label_target, device)
            x2, S2, L2 = getattr(self, 'Block2')(x1, label_target, device)
            x3, S3, L3 = getattr(self, 'Block3')(x2, label_target, device)
            x4, S4, L4 = getattr(self, 'Block4')(x3, label_target, device)
            x5, S5, L5 = getattr(self, 'Block5')(x4, label_target, device)
            x6, S6, L6 = getattr(self, 'Block6')(x5, label_target, device)
            x7, S7, L7 = getattr(self, 'Block7')(x6, label_target, device)
            x8, S8, L8 = getattr(self, 'Block8')(x7, label_target, device)
            out = self.UpBlock2(x8)
            return out, S1, S2, S3, S4, S5, S6, S7, S8, L1, L2, L3, L4, L5, L6, L7, L8

        else:
            if -1 in layers:
                layers.append(len(self.DownBlock) + len(self.UpBlock2) + 8)  # Assuming 8 ResnetGramGANBlock

            feats = []
            feats2= []
            x0 = self.DownBlock(input)
            if 0 in layers:
                feats.append(x0)
            if 0 in layers2:
                feats2.append(x0)
            x = x0
            S_all, L_all = [], []
            for i in range(8):
            #print("i:",i)
                x, S, L = getattr(self, 'Block' + str(i+1))(x, label_target, device)
                S_all.append(S)
                L_all.append(L)
                if i+1 in layers:
                    feats.append(x)
                if i+1 in layers2:
                    feats2.append(x)
                    #print("feats.shape",feats.shape)
                if i + 1 == layers[-1] and encode_only:
                    return feats,feats2  # 返回编码器部分的特征图
        # out = self.UpBlock2(x)
        # #print("encode_only:",encode_only)
        if encode_only:
            return feats,feats2
        #print("nihaoma")
        return out, S_all[0], S_all[1], S_all[2], S_all[3], S_all[4], S_all[5], S_all[6], S_all[7],L_all[0], L_all[1], L_all[2], L_all[3], L_all[4], L_all[5], L_all[6], L_all[7]


class ResnetGramGANBlock(nn.Module):
    def __init__(self, dim, use_bias):
        super(ResnetGramGANBlock, self).__init__()
        self.pad1 = nn.ReflectionPad2d(1)
        self.conv1 = nn.Conv2d(dim, dim, kernel_size=3, stride=1, padding=0, bias=use_bias)
        self.norm1 = GramLIN(dim)    #ResnetGramGANBlock 是 ResNet 块的变体，包含 Gram LIN 层。
        self.relu1 = nn.ReLU(True)

    def forward(self, x, target_label,device):
        out = self.pad1(x)
        out = self.conv1(out)
        out = self.norm1(out, target_label,device)
        S=self.norm1.S_A
        L=self.norm1.gramA_L1
        out = self.relu1(out)
        return out + x,S,L


class GramLIN(nn.Module):
    def __init__(self, num_features,eps=1e-5):
        super(GramLIN, self).__init__()
        self.eps = eps
        #weight_1:W
        self.weight_1=Parameter(torch.Tensor(num_features*num_features,4))
        self.gamma_1 = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.gamma_2 = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.beta_1 = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.beta_2 = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.rho = Parameter(torch.Tensor(1, num_features, 1, 1))

        self.X = Parameter(torch.Tensor(1,4))
        self.num_features=num_features
        torch.nn.init.normal_(self.weight_1, mean=0, std=1)
        self.rho.data.fill_(0.9)
        self.gamma_1.data.fill_(1.0)
        self.beta_1.data.fill_(1.0)
        self.gamma_2.data.fill_(0.0)
        self.beta_2.data.fill_(0.0)
        self.X.data.fill_(1.0)

    def forward(self,input,target_label,device):
        input_device = input.device
        target_label =target_label.to(input_device)
        self.weight_1 = self.weight_1.to(input_device)
        self.gamma_1 = self.gamma_1.to(input_device)
        self.gamma_2 = self.gamma_2.to(input_device)
        self.beta_1 = self.beta_1.to(input_device)
        self.beta_2 = self.beta_2.to(input_device)
        self.rho = self.rho.to(input_device)
        newlabel = torch.zeros((input.shape[0], 1, 4), device=input_device)
        # for i in range(4):
        #     if i == target_label:
        #         newlabel[:, :, i] = 1
        #     else:
        #         newlabel[:, :, i] = 0.05

        gram = gram_matrix(input, input_device).to(input_device)
        gram = gram.reshape(1, gram.shape[1] * gram.shape[2])
        theta = torch.mm(gram, self.weight_1).to(input_device)  # 确保 theta 在 input_device 上

        s_weight_1 = torch.sigmoid(self.weight_1)
        gramW = torch.mm(s_weight_1.t(), s_weight_1)
        gramW1 = torch.reciprocal(gramW)
        gramW2 = torch.sqrt(gramW1)
        gramA_ = torch.mm(torch.diag(torch.diag(gramW2)), gramW)
        gramA__ = torch.mm(gramA_, torch.diag(torch.diag(gramW2)))
        gramA = torch.div(gramA__, 4.0)
        self.gramA_L1 = torch.norm(gramA, p=1) - torch.trace(gramA)

        self.S_A = -1.0 / (torch.log2(torch.trace(torch.mm(gramA, gramA))))




        for i in range(input.shape[0]):
            if i==0:
                newweight=torch.mm(theta,target_label[i].t())
            else:newweight=torch.cat((newweight,torch.mm(target_label[i],self.weight[0])),0)

        self.gamma = self.gamma_1 * newweight + self.gamma_2
        beta = self.beta_1 * newweight + self.beta_2

        in_mean, in_var = torch.mean(input, dim=[2, 3], keepdim=True), torch.var(input, dim=[2, 3], keepdim=True)
        out_in = (input - in_mean) / torch.sqrt(in_var + self.eps)
        ln_mean, ln_var = torch.mean(input, dim=[1, 2, 3], keepdim=True), torch.var(input, dim=[1, 2, 3], keepdim=True)
        out_ln = (input - ln_mean) / torch.sqrt(ln_var + self.eps)
        out = self.rho.expand(input.shape[0], -1, -1, -1) * out_in + (1 - self.rho.expand(input.shape[0], -1, -1, -1)) * out_ln
        out = out * self.gamma.expand(input.shape[0], -1, -1, -1) + beta.expand(input.shape[0], -1, -1, -1)
        return out


class ILN(nn.Module):
    def __init__(self, num_features, eps=1e-5):
        super(ILN, self).__init__()
        self.eps = eps
        self.rho = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.gamma = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.beta = Parameter(torch.Tensor(1, num_features, 1, 1))
        self.rho.data.fill_(0.0)
        self.gamma.data.fill_(1.0)
        self.beta.data.fill_(0.0)

    def forward(self, input):
        in_mean, in_var = torch.mean(input, dim=[2, 3], keepdim=True), torch.var(input, dim=[2, 3], keepdim=True)
        out_in = (input - in_mean) / torch.sqrt(in_var + self.eps)
        ln_mean, ln_var = torch.mean(input, dim=[1, 2, 3], keepdim=True), torch.var(input, dim=[1, 2, 3], keepdim=True)
        out_ln = (input - ln_mean) / torch.sqrt(ln_var + self.eps)
        out = self.rho.expand(input.shape[0], -1, -1, -1) * out_in + (1-self.rho.expand(input.shape[0], -1, -1, -1)) * out_ln
        out = out * self.gamma.expand(input.shape[0], -1, -1, -1) + self.beta.expand(input.shape[0], -1, -1, -1)

        return out
